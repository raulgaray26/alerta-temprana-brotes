FROM apache/spark:3.5.8-scala2.12-java17-python3-ubuntu

USER root
# El clúster puede arrancar con el conector ya instalado. MLlib necesita numpy y pandas.
RUN set -eu; \
    maven=https://repo.maven.apache.org/maven2; \
    wget --https-only -nv -P /opt/spark/jars \
      "$maven/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.8/spark-sql-kafka-0-10_2.12-3.5.8.jar" \
      "$maven/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.8/spark-token-provider-kafka-0-10_2.12-3.5.8.jar" \
      "$maven/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar" \
      "$maven/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar"; \
    pip install --no-cache-dir numpy==1.26.4 pandas==2.0.3
WORKDIR /opt/proyecto
COPY tests/integration/spark_smoke.py /opt/proyecto/spark_smoke.py
COPY src /opt/proyecto/src
COPY data/curado /opt/proyecto/data/curado

ENV PYSPARK_PYTHON=python3 \
    PYTHONPATH=/opt/proyecto \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/spark/bin:$PATH
USER spark
