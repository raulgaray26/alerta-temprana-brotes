"""Prueba del clúster Spark, escritura en HDFS y acceso de Spark a Kafka."""

import os
from uuid import uuid4

from pyspark.sql import SparkSession, functions as sql


def main():
    master = os.environ["SPARK_MASTER_URL"]
    if not master.startswith("spark://"):
        raise ValueError("La prueba requiere el master distribuido de Spark")

    hdfs_uri = os.environ["HDFS_URI"].rstrip("/")
    if not hdfs_uri.startswith("hdfs://"):
        raise ValueError("La prueba requiere una URI de HDFS")
    # Carpeta temporal dentro de /processed; se borra al terminar.
    test_path = f"{hdfs_uri}/processed/_smoke-{uuid4().hex}"

    spark = (
        SparkSession.builder.appName("Prueba de humo HDFS/Kafka/Spark")
        .config("spark.hadoop.dfs.client.use.datanode.hostname", "true")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    jvm = spark.sparkContext._jvm
    path = jvm.org.apache.hadoop.fs.Path(test_path)
    filesystem = path.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())

    try:
        rows = spark.sparkContext.parallelize(range(8), 2).map(lambda value: (value**2,))
        data_path = f"{test_path}/cuadrados"
        spark.createDataFrame(rows, "valor long").write.parquet(data_path)
        result = spark.read.parquet(data_path).agg(sql.count("*"), sql.sum("valor")).first()
        if tuple(result) != (8, 140):
            raise RuntimeError(f"Resultado inesperado de Spark y HDFS: {result}")

        kafka = (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", os.environ["KAFKA_BOOTSTRAP_SERVERS"])
            .option("subscribe", "clima")
            .option("startingOffsets", "latest")
            .load()
        )
        query = (
            kafka.select("value")
            .writeStream.format("parquet")
            .option("checkpointLocation", f"{test_path}/checkpoint")
            .trigger(availableNow=True)
            .start(f"{test_path}/kafka")
        )
        try:
            if not query.awaitTermination(60):
                raise TimeoutError("La consulta de prueba contra Kafka no terminó en 60 segundos")
        finally:
            query.stop()

        print("Prueba de humo superada. Spark escribió y leyó Parquet y consultó Kafka.")
    finally:
        try:
            filesystem.delete(path, True)
        finally:
            spark.stop()


if __name__ == "__main__":
    main()
