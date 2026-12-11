#!/usr/bin/env bash
set -euo pipefail

export MSYS_NO_PATHCONV=1  # Git Bash en Windows: no traducir rutas del contenedor
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

# `docker compose wait` falla si los inicializadores ya terminaron: se consulta su código de salida.
for servicio in hdfs-init kafka-init; do
  contenedor=$(docker compose ps -aq "$servicio")
  [[ -n "$contenedor" && "$(docker wait "$contenedor")" == 0 ]] || { echo "$servicio no terminó bien" >&2; exit 1; }
done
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
