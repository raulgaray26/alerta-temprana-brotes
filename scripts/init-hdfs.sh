#!/usr/bin/env bash
set -euo pipefail

paths=()
for prefix in '' /demo; do
  paths+=(
    "$prefix/raw/msp/dengue"
    "$prefix/raw/msp/leptospirosis"
    "$prefix/raw/chirps"
    "$prefix/raw/sentinel1"
    "$prefix/raw/open_meteo"
    "$prefix/raw/geography"
    "$prefix/raw/population"
    "$prefix/processed/casos"
    "$prefix/processed/clima"
    "$prefix/processed/features"
    "$prefix/processed/training"
    "$prefix/processed/alertas"
    "$prefix/processed/provincias"
    "$prefix/processed/cuarentena"
    "$prefix/processed/checkpoints"
  )
  for disease in dengue leptospirosis; do
    for horizon in h2 h3 h4; do
      paths+=("$prefix/models/$disease/$horizon")
    done
  done
done

if [[ "${1:-}" == --check ]]; then
  hdfs dfs -ls -d "${paths[@]}"
else
  timeout 90s hdfs dfsadmin -safemode wait
  hdfs dfs -mkdir -p "${paths[@]}"
fi
