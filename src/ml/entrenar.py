"""Entrena y compara Random Forest y GBT por enfermedad y horizonte.

Validación temporal (nunca aleatoria): ajuste 2022 → valida 2023; ajuste 2022–2023 → valida
2024. Con esa validación se eligen algoritmo y umbral. La prueba 2025–2026 se evalúa al final.
"""

import argparse
import json
from datetime import datetime, timezone

from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier, RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

from src.common.spark import ANIO_PRUEBA, HORIZONTES, MODELS, PROCESSED, escribir_texto, existe, leer_texto, sesion
from src.features.variables import COLUMNAS

VERSION = "v3"  # cambiarla hace que el siguiente `up` reentrene; v3: agua de Sentinel-1
MANIFIESTO = f"{MODELS}/manifiesto.json"


def tuberia(algoritmo):
    comun = dict(featuresCol="features", labelCol="brote", weightCol="peso", seed=42)
    if algoritmo == "rf":
        modelo = RandomForestClassifier(numTrees=120, maxDepth=7, minInstancesPerNode=8, **comun)
    else:
        modelo = GBTClassifier(maxIter=40, maxDepth=3, stepSize=0.1, minInstancesPerNode=8, **comun)
    return Pipeline(stages=[VectorAssembler(inputCols=COLUMNAS, outputCol="features"), modelo])


def ajustar(algoritmo, datos):
    n, pos = datos.agg(F.count("*"), F.sum("brote")).first()
    if not pos or pos == n:
        raise ValueError("El conjunto de ajuste tiene una sola clase")
    # Peso inverso a la frecuencia: un brote no detectado pesa tanto como la clase común.
    peso = F.when(F.col("brote") == 1, n / (2 * pos)).otherwise(n / (2 * (n - pos)))
    return tuberia(algoritmo).fit(datos.withColumn("peso", peso))


def puntuar(modelo, datos):
    return modelo.transform(datos).withColumn("p", vector_to_array("probability")[1]).cache()


def metricas(pred, umbral, columna="p"):
    f = pred.agg(*[
        F.sum(((F.col(columna) >= umbral) == bool(a)).cast("int") * (F.col("brote") == b).cast("int")).alias(n)
        for n, a, b in (("vp", 1, 1), ("fp", 1, 0), ("fn", 0, 1), ("vn", 0, 0))
    ]).first()
    vp, fp, fn, vn = (int(f[k] or 0) for k in ("vp", "fp", "fn", "vn"))
    pre = vp / (vp + fp) if vp + fp else None
    rec = vp / (vp + fn) if vp + fn else None
    f1 = 2 * pre * rec / (pre + rec) if pre and rec else None
    f2 = 5 * vp / (5 * vp + 4 * fn + fp) if vp else None
    r = dict(vp=vp, fp=fp, fn=fn, vn=vn, precision=pre, recall=rec, f1=f1, f2=f2)
    if vp + fn and fp + vn:
        for clave, nombre in (("areaUnderROC", "auc"), ("areaUnderPR", "pr_auc")):
            r[nombre] = BinaryClassificationEvaluator(rawPredictionCol=columna, labelCol="brote", metricName=clave).evaluate(pred)
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}


def mejor_umbral(pares):
    """Umbral con mayor F2: el recall pesa más que la precisión, sin ignorarla."""
    def f2(u):
        vp = sum(p >= u and b for p, b in pares)
        fp = sum(p >= u and not b for p, b in pares)
        fn = sum(p < u and b for p, b in pares)
        return 5 * vp / (5 * vp + 4 * fn + fp) if vp else 0
    return max((round(0.1 + 0.025 * i, 3) for i in range(29)), key=f2)


def entrenables(datos):
    """Enfermedades con brotes y no brotes en 2022, el primer año de ajuste, en todos los horizontes."""
    filas = datos.where("anio_objetivo = 2022").groupBy("enfermedad", "horizonte_semanas").agg(F.min("brote").alias("a"), F.max("brote").alias("b")).collect()
    buenas = [f.enfermedad for f in filas if f.a == 0 and f.b == 1]
    return sorted(e for e in set(buenas) if buenas.count(e) == len(HORIZONTES))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--forzar", action="store_true", help="reentrena aunque ya existan modelos")
    a = p.parse_args()
    spark = sesion("MLlib - entrenar modelos")
    previo = json.loads(leer_texto(spark, MANIFIESTO)) if existe(spark, MANIFIESTO) else {"modelos": []}
    if not a.forzar and any(m["version"] == VERSION for m in previo["modelos"]):
        print("Ya hay modelos entrenados; usar --forzar para repetir.", flush=True)
        return
    datos = spark.read.option("basePath", f"{PROCESSED}/features").parquet(f"{PROCESSED}/features").where("brote is not null").cache()
    modelos = []
    enfermedades = entrenables(datos)
    for f in datos.select("enfermedad").distinct().collect():
        if f.enfermedad not in enfermedades:
            print(f"{f.enfermedad}: faltan casos de 2021 y 2022, se omite", flush=True)
    for enfermedad in enfermedades:
        for h in HORIZONTES:
            d = datos.where((F.col("enfermedad") == enfermedad) & (F.col("horizonte_semanas") == h)).repartition(4).cache()
            entrena, prueba = d.where(F.col("anio_objetivo") < ANIO_PRUEBA), d.where(F.col("anio_objetivo") >= ANIO_PRUEBA)
            candidatos = {}
            for algoritmo in ("rf", "gbt"):
                validacion = None
                for anio in (2023, 2024):
                    m = ajustar(algoritmo, entrena.where(F.col("anio_objetivo") < anio))
                    q = puntuar(m, entrena.where(F.col("anio_objetivo") == anio)).select("p", "brote")
                    validacion = q if validacion is None else validacion.unionByName(q)
                validacion = validacion.cache()
                umbral = mejor_umbral([(f.p, f.brote) for f in validacion.collect()])
                final = ajustar(algoritmo, entrena)
                final.write().overwrite().save(f"{MODELS}/{enfermedad}/h{h}/{VERSION}/{algoritmo}")
                importancias = final.stages[-1].featureImportances.toArray()
                candidatos[algoritmo] = dict(
                    umbral=umbral, validacion=metricas(validacion, umbral), prueba=metricas(puntuar(final, prueba), umbral),
                    importancias={c: round(float(v), 4) for c, v in sorted(zip(COLUMNAS, importancias), key=lambda x: -x[1])})
                print(enfermedad, h, algoritmo, umbral, candidatos[algoritmo]["validacion"], candidatos[algoritmo]["prueba"], flush=True)
            elegido = max(candidatos, key=lambda k: candidatos[k]["validacion"].get("auc") or 0)
            # Referencia ingenua: «si ya se superó el umbral, seguirá superado».
            ingenuo = metricas(prueba, 1.0, "razon_umbral")
            alto = candidatos[elegido]["umbral"]
            modelos.append(dict(
                enfermedad=enfermedad, horizonte=h, version=VERSION, algoritmo=elegido,
                ruta=f"/models/{enfermedad}/h{h}/{VERSION}/{elegido}", umbral_alto=alto, umbral_medio=round(alto / 2, 3),
                filas_entrenamiento=entrena.count(), filas_prueba=prueba.count(), candidatos=candidatos, ingenuo=ingenuo))
            d.unpersist()
    escribir_texto(spark, MANIFIESTO, json.dumps(dict(
        generado=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), variables=COLUMNAS,
        entrenamiento="objetivos 2022–2024 (2021 solo forma la referencia)", prueba="objetivos 2025–2026",
        criterio="mayor AUC en validación; umbral por F2 en validación", modelos=modelos), ensure_ascii=False))
    spark.stop()


if __name__ == "__main__":
    main()
