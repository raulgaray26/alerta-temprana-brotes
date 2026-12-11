"""Productor del tópico `clima`: convierte data/curado/clima.csv en eventos del contrato v1."""

import csv

VARIABLES = {"lluvia_mm": "CHIRPS v2 (HDX)", "temperatura_c": "Open-Meteo ERA5", "humedad_pct": "Open-Meteo ERA5",
             "agua_pct": "Sentinel-1 (GEE)", "cobertura_sar_pct": "Sentinel-1 (GEE)"}
TOPICO = "clima"


def leer(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return [dict(r, anio=int(r["anio"]), semana_epi=int(r["semana_epi"])) for r in csv.DictReader(f)]


def evento(fila, disponible):
    """Un valor vacío viaja como null: significa «no observado», no cero."""
    origen = {"version_fuente": "v1", "disponible_desde": disponible}
    e = {
        "event_id": f"clima-{fila['provincia_id']}-{fila['anio']}-{fila['semana_epi']:02}-v1",
        "provincia_id": fila["provincia_id"], "anio": fila["anio"], "semana_epi": fila["semana_epi"],
        "trazabilidad": {v: {"fuente": f, **origen} for v, f in VARIABLES.items()}, "es_sintetico": False,
    }
    e.update({v: float(fila[v]) if fila.get(v) else None for v in VARIABLES})
    return f"{fila['provincia_id']}|{fila['anio']}|{fila['semana_epi']}", e
