FROM apache/spark:3.5.8-scala2.12-java17-python3-ubuntu

USER root
# El clúster puede arrancar en la red interna con el conector ya instalado.
RUN set -eu; \
    maven=https://repo.maven.apache.org/maven2; \
    wget --https-only -nv -P /opt/spark/jars \
      "$maven/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.8/spark-sql-kafka-0-10_2.12-3.5.8.jar" \
      "$maven/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.8/spark-token-provider-kafka-0-10_2.12-3.5.8.jar" \
      "$maven/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar" \
      "$maven/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar"
COPY tests/integration/spark_smoke.py /opt/proyecto/spark_smoke.py

ENV PYSPARK_PYTHON=python3
USER spark
