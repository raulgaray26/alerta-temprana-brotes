"""Genera data/local/sentinel1/agua_sentinel1.js para pegar en el editor de Google Earth Engine.

El script calcula, por provincia y semana, el área cubierta por agua no permanente según
Sentinel-1 (VH). Exporta un CSV por año a Google Drive y muestra el mapa para el informe.
"""

import json
from pathlib import Path

import shapely
from shapely.geometry import mapping, shape

RAIZ = Path(__file__).resolve().parents[3]
SALIDA = RAIZ / "data/local/sentinel1/agua_sentinel1.js"
GUION = r"""// Agua estancada por provincia y semana epidemiológica con Sentinel-1 (VH).
// 1) Pega todo en https://code.earthengine.google.com y pulsa Run.
// 2) En la pestaña Tasks pulsa RUN en cada exportación (una por año).
// 3) Descarga los CSV de Drive a data/local/sentinel1/.
var provincias = ee.FeatureCollection(__PROVINCIAS__);
var BASE = ee.Date('2019-12-29');            // domingo de la SE 1 de 2020 = índice 0
var UMBRAL_VH = -20;                          // dB: el agua quieta refleja poca señal
var permanente = ee.Image('JRC/GSW1_4/GlobalSurfaceWater').select('occurrence').unmask(0).gte(80);
var altura = ee.Image('USGS/SRTMGL1_003');
var pendiente = ee.Terrain.slope(altura);
var sobreRio = ee.Image('MERIT/Hydro/v1_0_1').select('hnd');  // metros sobre el río más cercano
var apto = permanente.not().and(pendiente.lt(5)).and(altura.lt(1500)).and(sobreRio.lt(20)).unmask(0);
// Fuera quedan ríos y lagos, laderas en sombra de radar y el páramo, que el radar confunde con agua.

function agua(indice) {
  indice = ee.Number(indice);
  // El satélite tarda 12 días en volver: se mira la semana y la anterior, nunca el futuro.
  var desde = BASE.advance(indice.multiply(7).subtract(7), 'day');
  var col = ee.ImageCollection('COPERNICUS/S1_GRD')
    .filterBounds(provincias).filterDate(desde, desde.advance(14, 'day'))
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select('VH');
  var vacio = ee.Image.constant(0).toFloat().rename('VH').selfMask();
  var vh = ee.Image(ee.Algorithms.If(col.size().gt(0), col.median(), vacio)).focalMedian(60, 'circle', 'meters');
  return vh.lt(UMBRAL_VH).and(apto).rename('agua').addBands(vh.mask().rename('visto'));
}

function tabla(indice) {
  var areas = agua(indice).unmask(0).multiply(ee.Image.pixelArea());
  return areas.reduceRegions({collection: provincias, reducer: ee.Reducer.sum(), scale: 300, tileScale: 4})
    .map(function (f) {
      return ee.Feature(null, {provincia_id: f.get('provincia_id'), indice: indice,
                               agua_m2: f.get('agua'), visto_m2: f.get('visto')});
    });
}

var cortes = {2020: [0, 52], 2021: [53, 104], 2022: [105, 156], 2023: [157, 208], 2024: [209, 260], 2025: [261, 313], 2026: [314, 361]};
Object.keys(cortes).forEach(function (anio) {
  var r = cortes[anio];
  Export.table.toDrive({collection: ee.FeatureCollection(ee.List.sequence(r[0], r[1]).map(tabla)).flatten(),
    description: 'agua_' + anio, fileFormat: 'CSV', selectors: ['provincia_id', 'indice', 'agua_m2', 'visto_m2']});
});

// Mapa para el informe: una semana lluviosa de El Niño (SE 10 de 2024).
Map.setCenter(-79.6, -1.9, 9);
Map.addLayer(agua(218).select('visto').clip(provincias).selfMask(), {palette: ['ffd54f']}, 'Zona que vio el satélite', false);
Map.addLayer(agua(218).select('agua').clip(provincias).selfMask(), {palette: ['0066cc']}, 'Agua detectada, SE 10 de 2024');
Map.addLayer(provincias.style({color: '444444', fillColor: '00000000', width: 1}), {}, 'Provincias');
"""


def main():
    rasgos = json.loads((RAIZ / "data/curado/provincias.geojson").read_text(encoding="utf-8"))["features"]
    formas = shapely.coverage_simplify([shape(r["geometry"]) for r in rasgos], 0.02)
    partes = [f"ee.Feature(ee.Geometry({json.dumps(mapping(shapely.set_precision(g, 0.001)), separators=(',', ':'))}), "
              f"{{provincia_id: '{r['properties']['provincia_id']}'}})" for r, g in zip(rasgos, formas)]
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(GUION.replace("__PROVINCIAS__", "[\n" + ",\n".join(partes) + "\n]"), encoding="utf-8")
    print(SALIDA, SALIDA.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
