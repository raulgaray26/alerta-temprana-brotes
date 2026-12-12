"""Variables del modelo. Las usan igual el entrenamiento (batch) y el streaming.

Convención: se emite en la semana e con datos cerrados hasta e-1. Por eso *_lag_1 es la
última semana conocida. El objetivo es e+h, con h en 2, 3 y 4.
"""

from math import pi

from pyspark.sql import Window
from pyspark.sql import functions as F

from src.common.spark import ANIO_PRUEBA

COLUMNAS = [
    "lluvia_lag_1", "lluvia_lag_2", "lluvia_lag_3", "lluvia_lag_4", "agua_pct", "temperatura_c", "humedad_pct",
    "casos_lag_1", "casos_lag_2", "casos_lag_3", "casos_lag_4", "densidad_hab_km2",
    "lluvia_acum_4", "umbral_objetivo", "razon_umbral", "semana_sin", "semana_cos",
]
# Donde casi no hay casos, media + 2 DE queda en 1 o 2 y cualquier caso aislado sería «brote».
# En leptospirosis la mayoría de semanas tienen 0 casos: un caso aislado no cuenta como brote.
MINIMO_BROTE = {"dengue": 5, "leptospirosis": 1}
SIN_OBSERVACION = -1.0  # agua_pct sin imagen: los árboles la separan; no equivale a 0 %


def canal_endemico(casos, calendario, anios_objetivo=(2022, 2023, 2024, ANIO_PRUEBA)):
    """Media + 2 desviaciones por provincia, enfermedad y semana, con un mínimo de casos.

    Para el año A solo se usan años anteriores a A, con una ventana de ±2 semanas. El corte
    de 2025 sirve también para 2026: la referencia de prueba queda congelada en 2021–2024.
    """
    historia = casos.where("casos_semana is not null").select(
        "provincia_id", "enfermedad", F.col("anio").alias("anio_h"), F.col("semana_epi").alias("semana_h"), "casos_semana")
    semanas = calendario.select("semana_epi").distinct()
    cortes = calendario.sparkSession.createDataFrame([(a,) for a in anios_objetivo], "anio_canal int")
    distancia = F.abs(F.col("semana_h") - F.col("semana_epi"))
    distancia = F.least(distancia, F.lit(52) - distancia)
    minimo = F.lit(0)
    for enfermedad, casos_minimos in MINIMO_BROTE.items():
        minimo = F.when(F.col("enfermedad") == enfermedad, casos_minimos).otherwise(minimo)
    return (
        historia.crossJoin(F.broadcast(semanas)).where(distancia <= 2)
        .join(F.broadcast(cortes), (F.col("anio_h") < F.col("anio_canal")) & (F.col("anio_h") < ANIO_PRUEBA))
        .groupBy("provincia_id", "enfermedad", "semana_epi", "anio_canal")
        .agg(F.avg("casos_semana").alias("media"), F.stddev_samp("casos_semana").alias("desviacion"),
             F.count("*").alias("observaciones"))
        .where("observaciones >= 5")
        .withColumn("umbral", F.greatest(F.col("media") + 2 * F.col("desviacion"), minimo.cast("double")))
    )


def variables_base(casos, clima, provincias):
    """Una fila por provincia, enfermedad e indice_emision. Entradas con columna `indice`."""
    vc = Window.partitionBy("provincia_id").orderBy("indice")
    ve = Window.partitionBy("provincia_id", "enfermedad").orderBy("indice")

    def previo(columna, k, ventana):
        # Si falta una semana intermedia el rezago es nulo: nunca se toma otra semana por error.
        if k == 0:
            return F.col(columna).cast("double")
        return F.when(F.lag("indice", k).over(ventana) == F.col("indice") - k, F.lag(columna, k).over(ventana)).cast("double")

    c = clima.select(
        "provincia_id", "indice", *[previo("lluvia_mm", k, vc).alias(f"lluvia_lag_{k + 1}") for k in range(4)],
        F.col("temperatura_c").cast("double"), F.col("humedad_pct").cast("double"),
        F.coalesce(*[previo("agua_pct", k, vc) for k in range(4)]).alias("agua_pct"),
    )
    e = casos.select("provincia_id", "enfermedad", "indice",
                     *[previo("casos_semana", k, ve).alias(f"casos_lag_{k + 1}") for k in range(4)])
    return (
        e.join(c, ["provincia_id", "indice"])
        .join(F.broadcast(provincias.select("provincia_id", F.col("densidad_hab_km2").cast("double"))), "provincia_id")
        .withColumn("indice_emision", F.col("indice") + 1).drop("indice")
        .withColumn("lluvia_acum_4", sum(F.col(f"lluvia_lag_{k}") for k in range(1, 5)))
        .withColumn("agua_pct", F.coalesce("agua_pct", F.lit(SIN_OBSERVACION)))
    )


def con_horizonte(base, canal, calendario, horizonte):
    objetivo = calendario.select(F.col("indice").alias("indice_objetivo"), F.col("anio").alias("anio_objetivo"),
                                 F.col("semana_epi").alias("semana_epi_objetivo"))
    referencia = canal.select("provincia_id", "enfermedad", F.col("semana_epi").alias("semana_epi_objetivo"),
                              "anio_canal", F.col("umbral").alias("umbral_objetivo"))
    angulo = 2 * pi * F.col("semana_epi_objetivo") / 52.18
    return (
        base.withColumn("indice_objetivo", F.col("indice_emision") + horizonte)
        .join(F.broadcast(objetivo), "indice_objetivo")
        .withColumn("anio_canal", F.least("anio_objetivo", F.lit(ANIO_PRUEBA)))
        .join(F.broadcast(referencia), ["provincia_id", "enfermedad", "semana_epi_objetivo", "anio_canal"])
        .withColumn("razon_umbral", F.col("casos_lag_1") / (F.col("umbral_objetivo") + 1))
        .withColumn("semana_sin", F.sin(angulo)).withColumn("semana_cos", F.cos(angulo))
        .withColumn("horizonte_semanas", F.lit(horizonte))
        .dropna(subset=COLUMNAS)
    )
