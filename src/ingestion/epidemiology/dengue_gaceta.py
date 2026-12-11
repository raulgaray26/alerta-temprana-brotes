"""Casos semanales de dengue por provincia desde las curvas vectoriales de la gaceta ETV.

La gaceta no publica una tabla provincia × semana: publica un gráfico por provincia con una
curva por año. Las curvas son vectores, no imágenes. Por cada gráfico:
  1. el eje X se calibra con los números de semana impresos;
  2. el eje Y se calibra con las etiquetas de casos del año en curso (RANSAC);
  3. cada vértice se convierte en (año, semana, casos) y se redondea.
Control: el total del año en curso se compara con la tabla oficial acumulada por provincia.
Tableau corta la línea cuando una semana no tiene registros: se guarda como 0 notificado.
"""

import argparse
import itertools
import random
import re
import unicodedata
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import pandas as pd
import pymupdf

from src.common import calendario

RAIZ = Path(__file__).resolve().parents[3]
COLORES = {(.64, .81, .67): 2021, (.84, .81, .62): 2022, (.64, .67, .73): 2023, (.8, .8, .36): 2024,
           (.78, .82, .85): 2025, (.78, .32, 0.0): 2026}
ACTUAL = 2026


def normal(texto):
    t = unicodedata.normalize("NFD", texto.upper())
    return re.sub(r"[^A-Z ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def color(c):
    return tuple(round(x, 2) for x in c) if c else None


def ajustar(pares):
    """Mejor recta valor = a + b·y por consenso; devuelve a, b e inliers."""
    mejor = (0, None, None, [])
    combos = list(itertools.combinations(pares, 2))
    random.Random(7).shuffle(combos)
    for (y1, v1), (y2, v2) in combos[:6000]:
        if abs(y1 - y2) < 3 or v1 == v2:
            continue
        b = (v2 - v1) / (y2 - y1)
        if b >= 0:
            continue
        a = v1 - b * y1
        dentro = [(y, v) for y, v in pares if abs(a + b * y - v) < max(0.35, 0.004 * v)]
        if len(dentro) > mejor[0]:
            mejor = (len(dentro), a, b, dentro)
    _, _, _, dentro = mejor
    ys, vs = [p[0] for p in dentro], [p[1] for p in dentro]
    my, mv = sum(ys) / len(ys), sum(vs) / len(vs)
    b = sum((y - my) * (v - mv) for y, v in dentro) / sum((y - my) ** 2 for y in ys)
    return mv - b * my, b, len(dentro)


def graficos(pagina):
    titulos = []
    for b in pagina.get_text("blocks"):
        m = re.search(r"Casos de dengue en\s+(.+?)\s*,\s*hist", b[4].replace("\n", " "), re.I)
        if m:
            titulos.append((normal(m.group(1)).split(" Y ")[0], pymupdf.Rect(b[:4])))
    ancho, alto = pagina.rect.width, pagina.rect.height
    for nombre, r in titulos:
        misma_fila = [t for _, t in titulos if abs(t.y0 - r.y0) < 15]
        izquierda = min(misma_fila, key=lambda t: t.x0)
        if len(misma_fila) == 2:
            corte = max(t.x0 for t in misma_fila) - 4
            x0, x1 = (0, corte) if r == izquierda else (corte, ancho)
        else:
            x0, x1 = 0, ancho
        abajo = min([t.y0 for _, t in titulos if t.y0 > r.y1 + 15], default=alto)
        yield nombre, pymupdf.Rect(x0, r.y1, x1, abajo)


def eje_semanas(palabras, zona):
    filas = {}
    for w in palabras:
        if w[4].isdigit() and zona.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)):
            filas.setdefault(round((w[1] + w[3]) / 2 / 5), []).append(((w[0] + w[2]) / 2, int(w[4]), (w[1] + w[3]) / 2))
    filas = {k: filas.get(k, []) + filas.get(k + 1, []) for k in filas}
    fila = max(filas.values(), key=lambda f: len({v for _, v, _ in f if v <= 53}))
    xs, vs = [p[0] for p in fila], [p[1] for p in fila]
    mx, mv = sum(xs) / len(xs), sum(vs) / len(vs)
    b = sum((x - mx) * (v - mv) for x, v in zip(xs, vs)) / sum((x - mx) ** 2 for x in xs)
    return mv - b * mx, b, min(p[2] for p in fila)


def extraer(pagina, zona):
    palabras = pagina.get_text("words")
    ax, bx, y_eje = eje_semanas(palabras, zona)
    lineas, marcas = {}, {}
    for g in pagina.get_drawings():
        r = g["rect"]
        if not zona.contains(pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)) or r.y1 > y_eje + 2:
            continue
        if g["type"] == "s" and (anio := COLORES.get(color(g["color"]))) and (g["width"] or 0) > 1.5:
            puntos = [i for i in g["items"] if i[0] == "l"]
            if puntos:
                v = [puntos[0][1]] + [i[2] for i in puntos]
                lineas.setdefault(anio, []).append([(p.x, p.y) for p in v])
        elif g["type"] == "f" and (anio := COLORES.get(color(g["fill"]))) and "".join(i[0] for i in g["items"]) == "cccc" and r.width < 6:
            marcas.setdefault(anio, []).append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))

    # Calibración vertical con las etiquetas numéricas del año en curso.
    vertices = [p for l in lineas.get(ACTUAL, []) for p in l] + marcas.get(ACTUAL, [])
    pares = []
    for w in palabras:
        cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        if w[4].isdigit() and zona.contains(pymupdf.Point(cx, cy)) and cy < y_eje - 6:
            pares += [(y, int(w[4])) for x, y in set(vertices) if abs(x - cx) < 1.1 / bx and abs(y - cy) < 28]
    ay, by, apoyo = ajustar(list(dict.fromkeys(pares)))

    def valor(x, y):
        return round(ax + bx * x), ay + by * y

    etiquetas = [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2, int(w[4])) for w in palabras
                 if w[4].isdigit() and zona.contains(pymupdf.Point(w[0], w[1])) and w[3] < y_eje - 4]

    def rotulada(x, y):
        s, v = valor(x, y)
        return any(abs(ex - x) < 1.3 / bx and abs(ey - y) < 28 and n == round(v) for ex, ey, n in etiquetas)

    serie, desvio = {}, []
    for anio in sorted(COLORES.values()):
        for linea in lineas.get(anio, []):
            # 2019 y 2020 comparten color con 2026 en algunos gráficos: solo vale la línea con rótulos.
            if anio == ACTUAL and not any(rotulada(*p) for p in linea):
                continue
            for p in linea:
                s, v = valor(*p)
                serie[anio, s] = v
                desvio.append(abs(v - round(v)))
        for p in marcas.get(anio, []):
            s, v = valor(*p)
            if (anio, s) not in serie and (anio != ACTUAL or rotulada(*p)):
                serie[anio, s] = v
                desvio.append(abs(v - round(v)))
    return {k: max(0, round(v)) for k, v in serie.items()}, apoyo, sum(desvio) / len(desvio)


def tabla_oficial(pagina):
    """Casos acumulados del año en curso por provincia (columna final «Casos Total»)."""
    palabras = pagina.get_text("words")
    cab = next(w for w in palabras if w[4] == "PROVINCIA")
    totales = [w for w in palabras if w[4] == "Total" and abs(w[1] - cab[1]) < 3]
    x = max((w[0] + w[2]) / 2 for w in totales)
    filas = {}
    for n in palabras:
        if not re.fullmatch(r"[\d.]+", n[4]) or abs((n[0] + n[2]) / 2 - x) > 12 or not cab[3] < n[1] < cab[3] + 420:
            continue
        y = (n[1] + n[3]) / 2
        nombre = normal(" ".join(w[4] for w in palabras if w[2] < totales[0][0] and w[0] < 130
                                 and abs((w[1] + w[3]) / 2 - y) < 4 and normal(w[4])))
        if nombre:
            filas[nombre] = int(n[4].replace(".", ""))
    return filas


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", nargs="?", type=Path, default=RAIZ / "data/local/msp/ETV_Gaceta_48_2026.pdf")
    p.add_argument("--semana", type=int, default=48)
    p.add_argument("--salida", type=Path, default=RAIZ / "data/curado/casos_dengue.csv")
    a = p.parse_args()
    prov = pd.read_csv(RAIZ / "data/curado/provincias.csv", dtype={"provincia_id": str})
    codigos = {normal(n): c for n, c in zip(prov.provincia_nombre, prov.provincia_id)}
    doc = pymupdf.open(a.pdf)
    oficial = tabla_oficial(doc[1])
    filas = []
    print(f"{'provincia':18}{'2021':>7}{'2022':>7}{'2023':>7}{'2024':>7}{'2025':>7}{'2026':>7}{'oficial':>9}  apoyo desvío")
    for pagina in doc:
        for nombre, zona in graficos(pagina):
            nombre = "SANTO DOMINGO" if nombre.startswith("SANTO DOMINGO") else nombre
            codigo = codigos[nombre]
            try:
                serie, apoyo, desvio = extraer(pagina, zona)
            except Exception as error:
                print(f"{nombre:18} ERROR {error!r}")
                continue
            tot = {y: sum(v for (yy, _), v in serie.items() if yy == y) for y in range(2021, 2027)}
            print(f"{nombre:18}" + "".join(f"{tot[y]:7}" for y in tot) + f"{oficial.get(nombre, -1):9}  {apoyo:4} {desvio:.3f}")
            for y in range(2021, ACTUAL + 1):
                for s in range(1, (a.semana if y == ACTUAL else calendario.semanas_del_anio(y)) + 1):
                    cierre = calendario.rango(y, s)[1]
                    publicado = datetime.combine(cierre + timedelta(days=5), time(12), timezone.utc)
                    filas.append((codigo, y, s, "dengue", serie.get((y, s), 0), "MSP/ViEpi gaceta ETV",
                                  f"ETV-{ACTUAL}-SE{a.semana:02}", publicado.strftime("%Y-%m-%dT%H:%M:%SZ")))
    t = pd.DataFrame(filas, columns=["provincia_id", "anio", "semana_epi", "enfermedad", "casos_semana",
                                     "fuente", "version_fuente", "disponible_desde"])
    t.sort_values(["provincia_id", "anio", "semana_epi"]).to_csv(a.salida, index=False)
    print("Total por año:", t.groupby("anio").casos_semana.sum().to_dict(), "| provincias:", t.provincia_id.nunique(),
          "| oficial:", sum(oficial.values()))


if __name__ == "__main__":
    main()
