"""Carga data/curado a /raw, limpia y deja /processed en Parquet (anio, semana_epi)."""

import json
from pathlib import Path

from pyspark.sql import functions as F

from src.common.spark import HORIZONTES, MODELS, PROCESSED, RAW, escribir_texto, sesion, subir, tabla_calendario
from src.features.variables import canal_endemico, con_horizonte, variables_base

CURADO = Path("/opt/proyecto/data/curado")
LOCAL = Path("/opt/proyecto/data/local")  # descargas originales; solo existen en la PC que las bajó
ORIGINALES = {"msp": "msp/dengue", "chirps": "chirps", "open_meteo": "open_meteo", "sentinel1": "sentinel1", "geografia": "geography"}
CLAVE = ["provincia_id", "anio", "semana_epi"]


def preparar(spark):
    cal = tabla_calendario(spark).cache()
    rutas = []
    for archivo in sorted(CURADO.glob("casos_*.csv")):  # una enfermedad por archivo
        rutas.append(f"{RAW}/msp/{archivo.stem.removeprefix('casos_')}/{archivo.name}")
        subir(spark, archivo, rutas[-1])
    subir(spark, CURADO / "clima.csv", f"{RAW}/clima/clima.csv")
    subir(spark, CURADO / "provincias.csv", f"{RAW}/population/provincias.csv")
    subir(spark, CURADO / "provincias.geojson", f"{RAW}/geography/provincias.geojson")
    for carpeta, destino in ORIGINALES.items():
        for archivo in sorted((LOCAL / carpeta).glob("*")) if (LOCAL / carpeta).is_dir() else []:
            subir(spark, archivo, f"{RAW}/{destino}/originales/{archivo.name}")

    casos = (
        spark.read.csv(rutas, header=True, schema=(
            "provincia_id string, anio int, semana_epi int, enfermedad string, casos_semana int, fuente string, "
            "version_fuente string, disponible_desde string"))
        .where("provincia_id rlike '^[0-9]{2}$' and (casos_semana is null or casos_semana >= 0)")
        .dropDuplicates(CLAVE + ["enfermedad"]).join(F.broadcast(cal), ["anio", "semana_epi"])
    )
    clima = (
        spark.read.csv(f"{RAW}/clima/clima.csv", header=True, schema=(
            "provincia_id string, anio int, semana_epi int, lluvia_mm double, temperatura_c double, "
            "humedad_pct double, agua_pct double, cobertura_sar_pct double"))
        .dropDuplicates(CLAVE).join(F.broadcast(cal), ["anio", "semana_epi"])
    )
    provincias = spark.read.csv(f"{RAW}/population/provincias.csv", header=True, schema=(
        "provincia_id string, provincia_nombre string, anio_referencia int, poblacion int, area_km2 double, "
        "densidad_hab_km2 double, fuente string"))

    def semanal(df, nombre):
        df.repartition("anio").write.mode("overwrite").partitionBy("anio", "semana_epi").parquet(f"{PROCESSED}/{nombre}")

    semanal(casos, "casos")
    semanal(clima, "clima")
    provincias.coalesce(1).write.mode("overwrite").parquet(f"{PROCESSED}/provincias")

    def leer(nombre):
        return spark.read.schema(casos.schema if nombre == "casos" else clima.schema).parquet(f"{PROCESSED}/{nombre}")

    casos, clima = leer("casos").cache(), leer("clima").cache()
    canal_endemico(casos, cal).coalesce(1).write.mode("overwrite").parquet(f"{PROCESSED}/canal")
    canal = spark.read.parquet(f"{PROCESSED}/canal").cache()
    # Copia ligera para que el dashboard dibuje el umbral sin recalcularlo.
    columnas = ["provincia_id", "enfermedad", "semana_epi", "anio_canal", "umbral"]
    escribir_texto(spark, f"{MODELS}/canal.json", json.dumps([f.asDict() for f in canal.select(columnas).collect()]))

    base = variables_base(casos, clima, provincias).cache()
    real = casos.select("provincia_id", "enfermedad", F.col("indice").alias("indice_objetivo"),
                        F.col("casos_semana").alias("casos_objetivo"))
    tabla = None
    for h in HORIZONTES:
        # left: conserva las emisiones cuyo objetivo todavía no se conoce.
        t = con_horizonte(base, canal, cal, h).join(real, ["provincia_id", "enfermedad", "indice_objetivo"], "left")
        tabla = t if tabla is None else tabla.unionByName(t)
    emision = cal.select(F.col("indice").alias("indice_emision"), "anio", "semana_epi")
    tabla = (
        tabla.join(F.broadcast(emision), "indice_emision")
        .withColumn("brote", (F.col("casos_objetivo") > F.col("umbral_objetivo")).cast("int"))
    )
    semanal(tabla, "features")
    print(f"Batch listo: casos={casos.count()} clima={clima.count()} canal={canal.count()}", flush=True)


if __name__ == "__main__":
    s = sesion("Batch - preparar datos")
    preparar(s)
    s.stop()
