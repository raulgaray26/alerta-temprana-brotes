"""Pipeline en vivo: Kafka (casos-reportados, clima) → modelo → Kafka (alertas-riesgo) → HDFS.

Cada microlote valida los eventos, los guarda en HDFS, calcula las mismas variables que el
entrenamiento y emite una alerta por provincia y horizonte. Entrega al menos una vez: un
event_id repetido representa la misma alerta.
"""

import json
from datetime import datetime, timezone

from pyspark import StorageLevel
from pyspark.ml import PipelineModel
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

from src.common import calendario
from src.common.spark import HDFS, KAFKA, MODELS, PROCESSED, existe, leer_texto, sesion, tabla_calendario
from src.features.variables import con_horizonte, variables_base

CONTROL = f"{PROCESSED}/checkpoints"
MINIMO_PROVINCIAS = 20  # una semana se evalúa cuando hay clima y casos de casi todo el país
CASOS = "provincia_id string, anio int, semana_epi int, enfermedad string, casos_semana int, fuente string, version_fuente string, disponible_desde string, event_id string, es_sintetico boolean"
CLIMA = "provincia_id string, anio int, semana_epi int, lluvia_mm double, temperatura_c double, humedad_pct double, agua_pct double, cobertura_sar_pct double, event_id string, es_sintetico boolean"
ALERTA = "provincia_id string, enfermedad string, anio int, semana_epi int, anio_objetivo int, semana_epi_objetivo int, horizonte_semanas int, probabilidad_brote double, nivel_riesgo string, fecha_emision string, version_modelo string, umbral_casos double, event_id string, es_sintetico boolean"


class Pipeline:
    def __init__(self, spark):
        self.spark = spark
        self.cal = tabla_calendario(spark).cache()
        self.provincias = spark.read.parquet(f"{PROCESSED}/provincias").cache()
        self.canal = spark.read.parquet(f"{PROCESSED}/canal").cache()
        self.modelos = {}
        for m in json.loads(leer_texto(spark, f"{MODELS}/manifiesto.json"))["modelos"]:
            self.modelos[m["enfermedad"], m["horizonte"]] = (m, PipelineModel.load(HDFS + m["ruta"]))
        # Estado: las últimas semanas conocidas. Arranca con lo guardado en corridas previas.
        self.casos, self.clima = {}, {}
        for nombre, guardar in (("casos", self.sumar_casos), ("clima", self.sumar_clima)):
            if existe(spark, f"{PROCESSED}/eventos/{nombre}"):
                guardar(spark.read.parquet(f"{PROCESSED}/eventos/{nombre}").collect())
        # Historia anterior al replay, necesaria para los primeros rezagos.
        corte = calendario.a_indice(2025, 1)
        for nombre, guardar in (("casos", self.sumar_casos), ("clima", self.sumar_clima)):
            h = spark.read.parquet(f"{PROCESSED}/{nombre}")
            guardar(h.where((F.col("indice") >= corte - 6) & (F.col("indice") < corte)).collect())

    def sumar_casos(self, filas):
        semanas = set()
        for f in filas:
            i = calendario.a_indice(f.anio, f.semana_epi)
            self.casos[f.provincia_id, f.enfermedad, i] = f.casos_semana
            semanas.add((f.enfermedad, i))
        return semanas

    def sumar_clima(self, filas):
        semanas = set()
        for f in filas:
            i = calendario.a_indice(f.anio, f.semana_epi)
            self.clima[f.provincia_id, i] = (f.lluvia_mm, f.temperatura_c, f.humedad_pct, f.agua_pct)
            semanas.add(i)
        return semanas

    def procesar(self, lote, numero):
        lote = lote.persist(StorageLevel.MEMORY_ONLY)
        try:
            semana_valida = "anio between 2020 and 2027 and semana_epi between 1 and 53 and provincia_id rlike '^[0-9]{2}$'"
            valor = F.col("value").cast("string")
            casos = lote.where("topic = 'casos-reportados'").select(valor.alias("crudo"), F.from_json(valor, CASOS).alias("e")).select("crudo", "e.*")
            clima = lote.where("topic = 'clima'").select(valor.alias("crudo"), F.from_json(valor, CLIMA).alias("e")).select("crudo", "e.*")
            bien_casos = f"{semana_valida} and enfermedad in ('dengue','leptospirosis') and (casos_semana is null or casos_semana >= 0)"
            bien_clima = f"{semana_valida} and (lluvia_mm is null or lluvia_mm >= 0)"
            f_casos = casos.where(bien_casos).drop("crudo").collect()
            f_clima = clima.where(bien_clima).drop("crudo").collect()
            malos = casos.where(f"not coalesce({bien_casos}, false)").select("crudo").unionByName(
                clima.where(f"not coalesce({bien_clima}, false)").select("crudo")).collect()
            if malos:
                self.spark.createDataFrame([(m.crudo, "no cumple el contrato") for m in malos], "evento string, motivo string") \
                    .write.mode("append").json(f"{PROCESSED}/cuarentena")
            if f_casos:
                self.spark.createDataFrame(f_casos, CASOS).coalesce(1).write.mode("append").parquet(f"{PROCESSED}/eventos/casos")
            if f_clima:
                self.spark.createDataFrame(f_clima, CLIMA).coalesce(1).write.mode("append").parquet(f"{PROCESSED}/eventos/clima")
            tocadas = self.sumar_casos(f_casos)
            tocadas |= {(e, i) for i in self.sumar_clima(f_clima) for e in {k[0] for k in self.modelos}}
            listas = {(e, i) for e, i in tocadas if self.completa(e, i)}
            if listas:
                self.emitir(listas)
            print(f"Lote {numero}: {len(f_casos)} casos, {len(f_clima)} clima, {len(malos)} inválidos, "
                  f"semanas evaluadas {sorted({calendario.de_indice(i) for _, i in listas})}", flush=True)
        finally:
            lote.unpersist()

    def completa(self, enfermedad, i):
        con_casos = sum((p, enfermedad, i) in self.casos for p in self.ids)
        con_clima = sum((p, i) in self.clima for p in self.ids)
        return con_casos >= MINIMO_PROVINCIAS and con_clima >= MINIMO_PROVINCIAS

    @property
    def ids(self):
        if not hasattr(self, "_ids"):
            self._ids = [f.provincia_id for f in self.provincias.collect()]
        return self._ids

    def emitir(self, listas):
        indices = {i for _, i in listas}
        desde, hasta = min(indices) - 4, max(indices)
        casos = self.spark.createDataFrame(
            [(p, e, i, v) for (p, e, i), v in self.casos.items() if desde <= i <= hasta],
            "provincia_id string, enfermedad string, indice int, casos_semana int")
        clima = self.spark.createDataFrame(
            [(p, i, *v) for (p, i), v in self.clima.items() if desde <= i <= hasta],
            "provincia_id string, indice int, lluvia_mm double, temperatura_c double, humedad_pct double, agua_pct double")
        base = variables_base(casos, clima, self.provincias).where(F.col("indice_emision").isin([i + 1 for i in indices])).cache()
        ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        emision = self.cal.select(F.col("indice").alias("indice_emision"), "anio", "semana_epi")
        salida = None
        for (enfermedad, h), (m, modelo) in self.modelos.items():
            version = f"{m['algoritmo']}-{m['version']}"
            x = con_horizonte(base.where(F.col("enfermedad") == enfermedad), self.canal, self.cal, h)
            x = modelo.transform(x).withColumn("p", vector_to_array("probability")[1]).join(F.broadcast(emision), "indice_emision")
            x = x.select(
                "provincia_id", "enfermedad", "anio", "semana_epi", "anio_objetivo", "semana_epi_objetivo", "horizonte_semanas",
                F.round("p", 4).alias("probabilidad_brote"),
                F.when(F.col("p") >= m["umbral_alto"], "alto").when(F.col("p") >= m["umbral_medio"], "medio").otherwise("bajo").alias("nivel_riesgo"),
                F.lit(ahora).alias("fecha_emision"), F.lit(version).alias("version_modelo"),
                F.round("umbral_objetivo", 2).alias("umbral_casos"),
                F.concat_ws("-", F.lit("alerta"), "provincia_id", "enfermedad", "anio", "semana_epi", F.lit(f"h{h}"), F.lit(version)).alias("event_id"),
                F.lit(False).alias("es_sintetico"))
            salida = x if salida is None else salida.unionByName(x)
        salida.select(
            F.concat_ws("|", "provincia_id", "enfermedad", "anio", "semana_epi", "horizonte_semanas").alias("key"),
            F.to_json(F.struct(*salida.columns)).alias("value"),
        ).write.format("kafka").option("kafka.bootstrap.servers", KAFKA).option("topic", "alertas-riesgo").save()
        base.unpersist()


def main():
    spark = sesion("Streaming - alertas de brote")
    tuberia = Pipeline(spark)
    (spark.readStream.format("kafka").option("kafka.bootstrap.servers", KAFKA)
     .option("subscribe", "casos-reportados,clima").option("startingOffsets", "earliest")
     .option("maxOffsetsPerTrigger", 1000).option("failOnDataLoss", "false").load()
     .writeStream.queryName("calcular-riesgo").foreachBatch(tuberia.procesar)
     .option("checkpointLocation", f"{CONTROL}/calcular-riesgo").trigger(processingTime="2 seconds").start())
    (spark.readStream.format("kafka").option("kafka.bootstrap.servers", KAFKA)
     .option("subscribe", "alertas-riesgo").option("startingOffsets", "earliest").option("failOnDataLoss", "false").load()
     .select(F.from_json(F.col("value").cast("string"), ALERTA).alias("a")).select("a.*").where("provincia_id is not null")
     .coalesce(1).writeStream.queryName("guardar-alertas").format("parquet").partitionBy("anio", "semana_epi")
     .option("path", f"{PROCESSED}/alertas").option("checkpointLocation", f"{CONTROL}/guardar-alertas")
     .trigger(processingTime="30 seconds").start())
    print("Streaming listo: esperando eventos en Kafka.", flush=True)
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
