"""Temperatura y humedad semanales (ERA5) desde Open-Meteo.

Aproximación declarada: un punto por provincia (punto interior del polígono mayor), no un
promedio espacial. Se respeta el límite de peticiones del plan gratuito.
"""

import argparse
import json
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from shapely.geometry import shape

from src.common import calendario

RAIZ = Path(__file__).resolve().parents[3]
LOCAL = RAIZ / "data/local/open_meteo"
API = "https://archive-api.open-meteo.com/v1/archive"


def puntos():
    rasgos = json.loads((RAIZ / "data/curado/provincias.geojson").read_text(encoding="utf-8"))["features"]
    for r in rasgos:
        forma = shape(r["geometry"])
        if forma.geom_type == "MultiPolygon":
            forma = max(forma.geoms, key=lambda g: g.area)
        c = forma.representative_point()
        yield r["properties"]["provincia_id"], round(c.y, 3), round(c.x, 3)


def descargar(codigo, lat, lon, desde, hasta):
    destino = LOCAL / f"{codigo}_{desde}_{hasta}.json"
    if destino.exists():
        return json.loads(destino.read_text())
    for _ in range(8):
        r = requests.get(API, timeout=120, params=dict(
            latitude=lat, longitude=lon, start_date=desde, end_date=hasta, timezone="America/Guayaquil",
            daily="temperature_2m_mean,relative_humidity_2m_mean"))
        if r.status_code == 200:
            LOCAL.mkdir(parents=True, exist_ok=True)
            destino.write_text(r.text)
            time.sleep(15)
            return r.json()
        print(codigo, r.status_code, r.text[:120], flush=True)
        time.sleep(65)
    raise RuntimeError(f"Open-Meteo no respondió para {codigo}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--desde", type=date.fromisoformat, default=calendario.BASE)
    p.add_argument("--hasta", type=date.fromisoformat, default=date(2026, 12, 5))
    a = p.parse_args()
    partes = []
    for codigo, lat, lon in puntos():
        d = descargar(codigo, lat, lon, a.desde, a.hasta)["daily"]
        t = pd.DataFrame({"dia": pd.to_datetime(d["time"]).date, "temperatura_c": d["temperature_2m_mean"],
                          "humedad_pct": d["relative_humidity_2m_mean"]}).dropna()
        t[["anio", "semana_epi"]] = [calendario.de_fecha(x) for x in t.dia]
        s = t.groupby(["anio", "semana_epi"])[["temperatura_c", "humedad_pct"]].agg("mean")
        s = s[t.groupby(["anio", "semana_epi"]).size() == 7].round(2).reset_index()
        s.insert(0, "provincia_id", codigo)
        partes.append(s)
        print(codigo, len(s), flush=True)
    pd.concat(partes).to_csv(LOCAL / "temperatura_humedad_semanal.csv", index=False)


if __name__ == "__main__":
    main()
