"""Productor del tópico `casos-reportados`: lee data/curado/casos_<enfermedad>.csv."""

import csv

TOPICO = "casos-reportados"


def leer(carpeta):
    filas = []
    for ruta in sorted(carpeta.glob("casos_*.csv")):
        with open(ruta, encoding="utf-8", newline="") as f:
            filas += [dict(r, anio=int(r["anio"]), semana_epi=int(r["semana_epi"])) for r in csv.DictReader(f)]
    return filas


def evento(fila, disponible):
    clave = f"{fila['provincia_id']}-{fila['anio']}-{fila['semana_epi']:02}-{fila['enfermedad']}"
    return clave.replace("-", "|"), {
        "event_id": f"casos-{clave}-{fila['version_fuente']}", "provincia_id": fila["provincia_id"], "anio": fila["anio"],
        "semana_epi": fila["semana_epi"], "enfermedad": fila["enfermedad"],
        "casos_semana": int(fila["casos_semana"]) if fila["casos_semana"] != "" else None,
        "fuente": fila["fuente"], "version_fuente": fila["version_fuente"],
        "disponible_desde": fila.get("disponible_desde") or disponible, "es_sintetico": False,
    }
