"""Une lluvia, temperatura, humedad y agua (Sentinel-1) en data/curado/clima.csv.

Mientras no exista la exportación de Earth Engine, agua_pct y cobertura_sar_pct quedan
vacíos: vacío significa «no observado», nunca 0 %.
"""

from pathlib import Path

import pandas as pd

from src.common import calendario

RAIZ = Path(__file__).resolve().parents[3]
CLAVE = ["provincia_id", "anio", "semana_epi"]
TEXTO = {"provincia_id": str}


def agua_sentinel(carpeta):
    partes = [pd.read_csv(r, dtype=TEXTO) for r in sorted(carpeta.glob("agua_*.csv"))]
    if not partes:
        return pd.DataFrame(columns=CLAVE + ["agua_pct", "cobertura_sar_pct"])
    t = pd.concat(partes)
    t["provincia_id"] = t.provincia_id.str.zfill(2)
    t[["anio", "semana_epi"]] = [calendario.de_indice(int(i)) for i in t.indice]
    area = pd.read_csv(RAIZ / "data/curado/provincias.csv", dtype=TEXTO).set_index("provincia_id").area_km2 * 1e6
    t["cobertura_sar_pct"] = (100 * t.visto_m2 / t.provincia_id.map(area)).clip(0, 100).round(1)
    t["agua_pct"] = (100 * t.agua_m2 / t.visto_m2).where(t.cobertura_sar_pct >= 30).clip(0, 100).round(3)
    return t[CLAVE + ["agua_pct", "cobertura_sar_pct"]]


def main():
    local = RAIZ / "data/local"
    t = pd.read_csv(local / "chirps/lluvia_semanal.csv", dtype=TEXTO).merge(
        pd.read_csv(local / "open_meteo/temperatura_humedad_semanal.csv", dtype=TEXTO), on=CLAVE)
    agua = agua_sentinel(local / "sentinel1").astype({"anio": int, "semana_epi": int})
    t = t.merge(agua, on=CLAVE, how="left").sort_values(CLAVE)
    t.to_csv(RAIZ / "data/curado/clima.csv", index=False)
    print("Clima:", len(t), "filas,", t.provincia_id.nunique(), "provincias | última semana:",
          tuple(int(x) for x in t.sort_values(CLAVE[1:])[CLAVE[1:]].iloc[-1]), "| con agua:", int(t.agua_pct.notna().sum()))


if __name__ == "__main__":
    main()
