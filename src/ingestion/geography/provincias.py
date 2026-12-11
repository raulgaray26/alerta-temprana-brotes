"""Catálogo provincial: límites (HDX/INEC), población 2020 (INEC/UNFPA) y densidad.

Salidas: data/curado/provincias.csv, provincias.geojson (mapa, simplificado) y
data/local/geografia/provincias_detalle.geojson (para promedios espaciales).
"""

import io
import json
import zipfile
from pathlib import Path

import pandas as pd
import requests
import shapely
from pyproj import Transformer
from shapely.geometry import mapping, shape
from shapely.ops import transform

RAIZ = Path(__file__).resolve().parents[3]
CURADO, LOCAL = RAIZ / "data/curado", RAIZ / "data/local/geografia"
HDX = "https://data.humdata.org/dataset"
LIMITES = f"{HDX}/ab3c7592-3b0c-41cd-999a-2919a6b243f2/resource/cebeb2be-8933-4339-9364-e1c0ecb98dc8/download/ecu_admin_boundaries.geojson.zip"
POBLACION = f"{HDX}/538a4523-8d2f-4875-b2c6-e7ba2b85fcd8/resource/35aadfff-a5c2-4de2-8c70-2202b7d96828/download/ecu_admpop_adm1_2020.csv"
NOMBRES = {
    "01": "Azuay", "02": "Bolívar", "03": "Cañar", "04": "Carchi", "05": "Cotopaxi", "06": "Chimborazo",
    "07": "El Oro", "08": "Esmeraldas", "09": "Guayas", "10": "Imbabura", "11": "Loja", "12": "Los Ríos",
    "13": "Manabí", "14": "Morona Santiago", "15": "Napo", "16": "Pastaza", "17": "Pichincha",
    "18": "Tungurahua", "19": "Zamora Chinchipe", "20": "Galápagos", "21": "Sucumbíos", "22": "Orellana",
    "23": "Santo Domingo", "24": "Santa Elena",
}


def descargar(url, destino):
    if not destino.exists():
        respuesta = requests.get(url, timeout=300)
        respuesta.raise_for_status()
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(respuesta.content)
    return destino.read_bytes()


def main():
    archivo = zipfile.ZipFile(io.BytesIO(descargar(LIMITES, LOCAL / "limites.zip")))
    capa = next(n for n in archivo.namelist() if "admin1" in n.lower() and n.endswith("json"))
    partes = {}
    for rasgo in json.loads(archivo.read(capa))["features"]:
        codigo = rasgo["properties"]["adm1_pcode"][-2:]
        if codigo in NOMBRES:  # excluye zonas no delimitadas
            partes[codigo] = shapely.make_valid(shape(rasgo["geometry"]))
    if set(partes) != set(NOMBRES):
        raise RuntimeError(f"Faltan provincias en la fuente: {set(NOMBRES) - set(partes)}")

    codigos = sorted(partes)
    # Equivalente de área para Sudamérica: las áreas en km² no se distorsionan.
    proyectar = Transformer.from_crs(4326, "ESRI:102033", always_xy=True).transform
    area = {c: transform(proyectar, partes[c]).area / 1e6 for c in codigos}

    pob = pd.read_csv(io.BytesIO(descargar(POBLACION, LOCAL / "poblacion_2020.csv")), encoding="utf-8-sig")
    pob = {str(c)[2:]: int(t) for c, t in zip(pob.ADM1_PCODE, pob.T_TL)}

    CURADO.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([
        dict(provincia_id=c, provincia_nombre=NOMBRES[c], anio_referencia=2020, poblacion=pob[c],
             area_km2=round(area[c], 1), densidad_hab_km2=round(pob[c] / area[c], 3),
             fuente="INEC/UNFPA COD-PS 2020; límites HDX COD-AB")
        for c in codigos
    ]).to_csv(CURADO / "provincias.csv", index=False)

    def guardar(ruta, tolerancia, decimales):
        # coverage_simplify conserva los bordes compartidos: no deja huecos entre provincias.
        formas = shapely.coverage_simplify([partes[c] for c in codigos], tolerancia)
        rasgos = []
        for c, forma in zip(codigos, formas):
            if forma.geom_type == "MultiPolygon" and tolerancia > 0.005:
                piezas = sorted(forma.geoms, key=lambda g: -g.area)
                forma = shapely.MultiPolygon([p for i, p in enumerate(piezas) if i == 0 or p.area > 0.0012])
            forma = shapely.set_precision(forma, 10**-decimales)
            rasgos.append({"type": "Feature", "id": c, "properties": {"provincia_id": c, "nombre": NOMBRES[c]},
                           "geometry": mapping(forma)})
        ruta.write_text(json.dumps({"type": "FeatureCollection", "features": rasgos}, ensure_ascii=False,
                                   separators=(",", ":")), encoding="utf-8")

    guardar(CURADO / "provincias.geojson", 0.01, 4)
    guardar(LOCAL / "provincias_detalle.geojson", 0.002, 5)
    print("Provincias:", len(codigos), "| población:", sum(pob[c] for c in codigos), "| km²:", round(sum(area.values())))


if __name__ == "__main__":
    main()
