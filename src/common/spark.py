"""Sesión de Spark, rutas de HDFS y utilidades compartidas por los trabajos del clúster."""

import os

from pyspark.sql import SparkSession

from src.common import calendario

HDFS = os.environ.get("HDFS_URI", "hdfs://hdfs-namenode:9000").rstrip("/")
KAFKA = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
RAW, PROCESSED, MODELS = f"{HDFS}/raw", f"{HDFS}/processed", f"{HDFS}/models"
HORIZONTES = (2, 3, 4)
ANIO_PRUEBA = 2025  # desde aquí el canal endémico y los modelos quedan congelados


def sesion(nombre):
    spark = (
        SparkSession.builder.appName(nombre)
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.hadoop.dfs.client.use.datanode.hostname", "true")
        .config("spark.hadoop.dfs.replication", "1")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    return spark


def tabla_calendario(spark, hasta=2028):
    filas = [
        (calendario.a_indice(a, s), a, s)
        for a in range(2020, hasta) for s in range(1, calendario.semanas_del_anio(a) + 1)
    ]
    return spark.createDataFrame(filas, "indice int, anio int, semana_epi int")


def _fs(spark, ruta):
    camino = spark._jvm.org.apache.hadoop.fs.Path(ruta)
    return camino, camino.getFileSystem(spark._jsc.hadoopConfiguration())


def existe(spark, ruta):
    camino, fs = _fs(spark, ruta)
    return fs.exists(camino)


def subir(spark, local, destino):
    camino, fs = _fs(spark, destino)
    fs.mkdirs(camino.getParent())
    fs.copyFromLocalFile(False, True, spark._jvm.org.apache.hadoop.fs.Path(f"file://{local}"), camino)


def escribir_texto(spark, ruta, texto):
    camino, fs = _fs(spark, ruta)
    salida = fs.create(camino, True)
    salida.write(bytearray(texto, "utf-8"))
    salida.close()


def leer_texto(spark, ruta):
    return "\n".join(f.value for f in spark.read.text(ruta, wholetext=True).collect())
