#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

docker compose wait hdfs-init kafka-init
docker compose exec -T hdfs-namenode bash /opt/proyecto/init-hdfs.sh --check
docker compose run --rm --no-deps kafka-init --check
docker compose exec -T spark-master bash -c '
  exec timeout 180s /opt/spark/bin/spark-submit \
    --master "$SPARK_MASTER_URL" \
    --conf spark.driver.host=spark-master \
    --conf spark.cores.max=2 \
    --executor-memory 1g \
    /opt/proyecto/spark_smoke.py
'
