#!/usr/bin/env bash
set -euo pipefail

kafka_topics=(/opt/kafka/bin/kafka-topics.sh --bootstrap-server "${KAFKA_BOOTSTRAP_SERVERS:?Definir KAFKA_BOOTSTRAP_SERVERS}")
partitions=1
replicas=1

for topic in casos-reportados clima alertas-riesgo; do
  if [[ "${1:-}" != --check ]]; then
    "${kafka_topics[@]}" --create --if-not-exists --topic "$topic" \
      --partitions "$partitions" --replication-factor "$replicas"
  fi

  description=$("${kafka_topics[@]}" --describe --topic "$topic")
  if ! grep -Eq "PartitionCount: $partitions[[:space:]]+ReplicationFactor: $replicas([[:space:]]|$)" <<< "$description"; then
    printf 'Configuración inesperada para %s:\n%s\n' "$topic" "$description" >&2
    exit 1
  fi
  printf '%s\n' "$description"
done
