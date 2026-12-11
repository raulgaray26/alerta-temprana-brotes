"""Lluvia semanal por provincia desde CHIRPS v2.

Fuente: producto CHIRPS agregado por provincia que publica el PMA en HDX (CC BY). Viene por
década (bloques de ~10 días). Cada bloque se reparte en partes iguales entre sus días y los
días se suman por semana epidemiológica. Limitación: se pierde el detalle diario.
"""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from src.common import calendario

RAIZ = Path(__file__).resolve().parents[3]
LOCAL = RAIZ / "data/local/chirps"
URL = ("https://data.humdata.org/dataset/71e7771b-fbb6-4a57-a63f-d149567ea6a4/resource/"
       "88ea921b-257f-4a5c-b603-4ec1566e854e/download/ecu-rainfall-subnat-full.csv")


def fin_decada(inicio):
    if inicio.day < 21:
        return inicio + timedelta(days=9)
    return (inicio.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def main():
    crudo = LOCAL / "hdx_ecu_rainfall.csv"
    if not crudo.exists():
        LOCAL.mkdir(parents=True, exist_ok=True)
        r = requests.get(URL, timeout=300)
        r.raise_for_status()
        crudo.write_bytes(r.content)
    t = pd.read_csv(crudo, low_memory=False)
    t = t[(t.adm_level == 1) & t.PCODE.astype(str).str.fullmatch(r"EC\d\d") & (t.date >= "2019-12-01") & (t.version != "forecast")]
    # La zona no delimitada comparte código con Imbabura: se conserva la unidad con más celdas.
    t = t.sort_values("n_pixels").drop_duplicates(["PCODE", "date"], keep="last")
    filas = []
    for fila in t.itertuples():
        inicio = date.fromisoformat(fila.date)
        dias = (fin_decada(inicio) - inicio).days + 1
        for i in range(dias):
            filas.append((fila.PCODE[2:], *calendario.de_fecha(inicio + timedelta(days=i)), fila.rfh / dias))
    d = pd.DataFrame(filas, columns=["provincia_id", "anio", "semana_epi", "mm"])
    d = d.groupby(["provincia_id", "anio", "semana_epi"])["mm"].agg(["sum", "count"]).reset_index()
    d = d[(d["count"] == 7) & (d.anio >= 2020)].rename(columns={"sum": "lluvia_mm"}).drop(columns="count")
    d.round({"lluvia_mm": 2}).to_csv(LOCAL / "lluvia_semanal.csv", index=False)
    print("Lluvia:", len(d), "filas |", d.provincia_id.nunique(), "provincias | hasta", tuple(int(x) for x in d[["anio", "semana_epi"]].iloc[-1]))


if __name__ == "__main__":
    main()
