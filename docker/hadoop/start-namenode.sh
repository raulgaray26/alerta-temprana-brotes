#!/usr/bin/env bash
set -euo pipefail

name_dir=/var/lib/hadoop/name
if [[ ! -f "$name_dir/current/VERSION" ]]; then
  volume_entry=$(find "$name_dir" -mindepth 1 -maxdepth 1 -print -quit)
  if [[ -n "$volume_entry" ]]; then
    printf 'El volumen NameNode contiene archivos pero falta current/VERSION. Revisar el volumen antes de iniciar.\n' >&2
    exit 1
  fi
  hdfs namenode -format -nonInteractive
fi

exec hdfs namenode
