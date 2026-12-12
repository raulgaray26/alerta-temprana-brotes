#!/usr/bin/env python3
"""
Extrae los casos semanales de leptospirosis por provincia de los boletines
de Eventos Zoonóticos del MSP (Ecuador) y genera casos_leptospirosis.csv.

Uso:
    pip install requests pdfplumber
    python extraer_leptospirosis.py --prueba          # 3 PDF, muestra la tabla, no escribe CSV
    python extraer_leptospirosis.py                   # corre todos y escribe el CSV
    python extraer_leptospirosis.py --debug pdfs/X.pdf   # ver texto y tablas de un PDF
    python extraer_leptospirosis.py --col 3           # fuerza la columna del acumulado (base 0)
"""
import argparse
import csv
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

import pdfplumber
import requests

API = "https://www.salud.gob.ec/wp-json/wp/v2/media"
# Las dos búsquedas pedidas, más una tercera por si hay boletines con otro nombre.
CONSULTAS = ["zoonotic", "Eventos_Zoo", "leptospirosis"]
ANIO_MIN, ANIO_MAX = 2021, 2026
CARPETA_PDF = Path("pdfs")
SALIDA = Path("casos_leptospirosis.csv")
COLUMNAS = ["provincia_id", "anio", "semana_epi", "enfermedad", "casos_semana",
            "fuente", "version_fuente", "disponible_desde"]

PROVINCIAS = {
    "azuay": "01", "bolivar": "02", "canar": "03", "carchi": "04",
    "cotopaxi": "05", "chimborazo": "06", "el oro": "07", "esmeraldas": "08",
    "guayas": "09", "imbabura": "10", "loja": "11", "los rios": "12",
    "manabi": "13", "morona santiago": "14", "napo": "15", "pastaza": "16",
    "pichincha": "17", "tungurahua": "18", "zamora chinchipe": "19",
    "galapagos": "20", "sucumbios": "21", "orellana": "22",
    "santo domingo": "23", "santa elena": "24",
}
TODOS_IDS = [f"{i:02d}" for i in range(1, 25)]


# ---------- utilidades ----------
def norm(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.lower()).strip()


def prov_id(celda):
    c = norm(celda)
    for nombre, pid in PROVINCIAS.items():
        if c == nombre or c.startswith(nombre + " "):
            return pid
    return None


def entero(celda):
    s = (celda or "").replace("\u00a0", "").replace(" ", "")
    if s in ("-", "–", "—"):
        return 0
    if re.fullmatch(r"\d{1,3}(\.\d{3})+|\d+", s):
        return int(s.replace(".", ""))
    return None


# ---------- listado y descarga ----------
def listar_boletines(sesion):
    vistos = {}
    for q in CONSULTAS:
        pagina = 1
        while True:
            r = sesion.get(API, params={"search": q, "per_page": 100, "page": pagina}, timeout=60)
            if r.status_code == 400:  # WordPress responde 400 al pasarse de la última página
                break
            r.raise_for_status()
            items = r.json()
            if not items:
                break
            for it in items:
                url = it.get("source_url", "")
                if it.get("mime_type") == "application/pdf" and url.lower().endswith(".pdf"):
                    vistos[it["id"]] = it
            if len(items) < 100:
                break
            pagina += 1
        print(f"  búsqueda '{q}': {len(vistos)} PDF acumulados")
    # un boletín de 2021 no pudo publicarse antes de 2021
    return [it for it in vistos.values() if int(it["date"][:4]) >= ANIO_MIN]


def descargar(sesion, it):
    CARPETA_PDF.mkdir(exist_ok=True)
    ruta = CARPETA_PDF / f"{it['id']}_{Path(it['source_url']).name}"
    if ruta.exists() and ruta.stat().st_size > 0:
        return ruta
    for intento in range(3):
        try:
            r = sesion.get(it["source_url"], timeout=120)
            r.raise_for_status()
            ruta.write_bytes(r.content)
            time.sleep(0.3)
            return ruta
        except requests.RequestException as e:
            if intento == 2:
                raise
            print(f"    reintentando {ruta.name}: {e}")
            time.sleep(2)


# ---------- año y semana ----------
def detectar_se_anio(texto, nombre, fecha):
    t = texto[:4000]
    avisos = []
    se_txt = None
    m = (re.search(r"semana\s+epidemiol[oó]gica\s*(?:n[°ºo.]*\s*)?(\d{1,2})", t, re.I)
         or re.search(r"\bSE\.?\s*(\d{1,2})\b", t, re.I))
    if m:
        se_txt = int(m.group(1))
    m = re.search(r"(?<![A-Za-z])SEM?[-_ ]*(\d{1,2})(?!\d)", nombre, re.I)
    se_nom = int(m.group(1)) if m else None
    se = se_nom or se_txt
    if se_txt and se_nom and se_txt != se_nom:
        avisos.append(f"SE distinta: texto={se_txt} nombre={se_nom} (se usa el nombre)")

    anios = re.findall(r"\b(20[12]\d)\b", t)
    anio_txt = int(Counter(anios).most_common(1)[0][0]) if anios else None
    m = re.search(r"(20[12]\d)", nombre)
    anio_nom = int(m.group(1)) if m else None
    anio = anio_nom or anio_txt
    if anio_txt and anio_nom and anio_txt != anio_nom:
        avisos.append(f"año distinto: texto={anio_txt} nombre={anio_nom} (se usa el nombre)")
    if anio is None:
        anio = int(fecha[:4])
        avisos.append("año tomado de la fecha de publicación")
    return se, anio, avisos


# ---------- tabla de leptospirosis ----------
def leer_filas(filas, col_forzada=None):
    filas = [[(c or "").replace("\n", " ").strip() for c in f] for f in filas]
    datos = []
    for i, f in enumerate(filas):
        for j, c in enumerate(f):
            pid = prov_id(c)
            if pid:
                datos.append((pid, i, j))
                break
    if len(datos) < 10:
        return None
    pcol = Counter(j for _, _, j in datos).most_common(1)[0][0]
    datos = [d for d in datos if d[2] == pcol]
    primera = min(i for _, i, _ in datos)
    encabezado = filas[:primera]
    ncols = max(len(f) for f in filas)

    col = col_forzada
    if col is None:  # columna cuyo encabezado dice "acumulado"
        for j in range(ncols):
            if j == pcol:
                continue
            h = norm(" ".join(f[j] for f in encabezado if j < len(f)))
            if "acumul" in h:
                col = j
                break
    if col is None:  # primera columna con enteros a la derecha de la provincia
        for j in range(pcol + 1, ncols):
            vals = [entero(filas[i][j]) for _, i, _ in datos if j < len(filas[i])]
            if sum(v is not None for v in vals) >= 0.7 * len(datos):
                col = j
                break
    if col is None or col == pcol:
        return None

    out = {}
    for pid, i, _ in datos:
        v = entero(filas[i][col]) if col < len(filas[i]) else None
        if v is not None:
            out[pid] = v
    if sum(out.values()) == 0:  # tabla vacía o columna equivocada
        return None
    return out, col, pcol


def extraer_leptospirosis(pdf, col_forzada=None):
    """Devuelve (dict provincia_id -> acumulado, info) o (None, motivo)."""
    ajustes = [None, {"vertical_strategy": "text", "horizontal_strategy": "text"}]
    mejor = None
    for npag, page in enumerate(pdf.pages, start=1):
        if "leptospirosis" not in norm(page.extract_text() or ""):
            continue
        for aj in ajustes:
            try:
                tablas = page.find_tables(aj) if aj else page.find_tables()
            except Exception:
                continue
            for tb in tablas:
                res = leer_filas(tb.extract(), col_forzada)
                if not res:
                    continue
                datos, col, pcol = res
                sobre = ""
                top = tb.bbox[1]
                if top > 5:
                    try:
                        sobre = norm(page.crop((0, max(0, top - 90), page.width, top)).extract_text() or "")
                    except Exception:
                        pass
                propio = norm(" ".join(" ".join(c or "" for c in f) for f in tb.extract()))
                menciona = "leptospirosis" in sobre or "leptospirosis" in propio
                puntaje = (menciona, len(datos))
                if mejor is None or puntaje > mejor[0]:
                    mejor = (puntaje, datos, f"pág {npag}, columna {col}, estrategia {'texto' if aj else 'líneas'}"
                             + ("" if menciona else ", SIN título leptospirosis cerca"))
            if mejor and mejor[0][0]:
                break  # ya hay una tabla claramente de leptospirosis
    if not mejor:
        return None, "no se encontró tabla de leptospirosis con provincias"
    return mejor[1], mejor[2]


# ---------- depuración ----------
def modo_debug(ruta, todas=False):
    with pdfplumber.open(ruta) as pdf:
        print(f"{len(pdf.pages)} páginas")
        for n, page in enumerate(pdf.pages, start=1):
            if not todas and "leptospirosis" not in norm(page.extract_text() or ""):
                continue
            print(f"\n===== PÁGINA {n} =====")
            print(page.extract_text())
            for k, tb in enumerate(page.find_tables()):
                print(f"--- tabla {k} ---")
                for fila in tb.extract():
                    print(fila)


# ---------- principal ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", action="store_true", help="procesa 3 PDF y muestra la tabla, sin escribir CSV")
    ap.add_argument("--debug", metavar="PDF", help="imprime texto y tablas de un PDF")
    ap.add_argument("--todas", action="store_true", help="con --debug, imprime todas las páginas")
    ap.add_argument("--col", type=int, default=None, help="columna (base 0) del acumulado, si falla la detección")
    args = ap.parse_args()

    if args.debug:
        modo_debug(args.debug, args.todas)
        return

    sesion = requests.Session()
    sesion.headers["User-Agent"] = "Mozilla/5.0 (proyecto academico UEES)"
    print("Listando boletines...")
    items = sorted(listar_boletines(sesion), key=lambda x: x["date_gmt"])
    print(f"{len(items)} PDF candidatos (2021 en adelante por fecha de subida)")
    if not items:
        sys.exit("No se encontró ningún PDF. Revisa tu conexión o abre la URL de la API en el navegador.")

    if args.prueba:
        idx = sorted({0, len(items) // 2, len(items) - 1})
        items = [items[i] for i in idx]

    boletines = {}  # (anio, se) -> {"cum": {...}, "fecha": ..., "id": ...}
    for it in items:
        nombre = Path(it["source_url"]).name
        fecha = it["date_gmt"]
        try:
            ruta = descargar(sesion, it)
            with pdfplumber.open(ruta) as pdf:
                texto = "\n".join((p.extract_text() or "") for p in pdf.pages[:2])
                se, anio, avisos = detectar_se_anio(texto, nombre, fecha)
                if se is None:
                    print(f"[OMITIDO] {nombre}: no se pudo detectar la semana")
                    continue
                if not (ANIO_MIN <= anio <= ANIO_MAX):
                    print(f"[fuera de rango] {nombre}: año {anio}")
                    continue
                datos, info = extraer_leptospirosis(pdf, args.col)
        except Exception as e:  # un PDF dañado no debe tumbar todo
            print(f"[ERROR] {nombre}: {e}")
            continue
        if datos is None:
            print(f"[SIN TABLA] {nombre} (SE {se}/{anio}): {info}")
            continue
        for a in avisos:
            print(f"[aviso] {nombre}: {a}")
        clave = (anio, se)
        if clave in boletines and boletines[clave]["fecha"] <= fecha:
            continue  # duplicado: se queda el más antiguo
        boletines[clave] = {"cum": datos, "fecha": fecha, "id": it["id"], "nombre": nombre, "info": info}
        print(f"[ok] {nombre} (subido {fecha[:10]}) -> {anio} SE{se:02d} | {info} | total acumulado {sum(datos.values())}")

        if args.prueba:
            print(f"\n  Tabla extraída de {nombre} (año {anio}, SE {se}):")
            print(f"  {'id':<4}{'acumulado':>10}")
            for pid in TODOS_IDS:
                print(f"  {pid:<4}{datos.get(pid, 0):>10}{'' if pid in datos else '   (no aparece -> 0)'}")
            print()

    if args.prueba:
        print("Modo prueba: no se escribió CSV. Compara estas tablas con el PDF y, si la columna "
              "no es la del acumulado, repite con --col N.")
        return

    # casos semanales = acumulado - acumulado de la semana anterior
    filas = []
    for (anio, se) in sorted(boletines):
        b = boletines[(anio, se)]
        prev = boletines.get((anio, se - 1))
        fecha_iso = b["fecha"][:19] + "Z"  # date_gmt de la API, en UTC
        for pid in TODOS_IDS:
            cum = b["cum"].get(pid, 0)
            if se == 1:
                casos = cum
            elif prev is None:
                casos = ""
            else:
                casos = max(cum - prev["cum"].get(pid, 0), 0)
            filas.append([pid, anio, se, "leptospirosis", casos,
                          "MSP/DNVE Eventos Zoonóticos", f"ZOO-{anio}-SE{se:02d}", fecha_iso])

    with SALIDA.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNAS)
        w.writerows(filas)

    print(f"\nEscrito {SALIDA} con {len(filas)} filas")
    print("Cobertura por año (semanas con boletín / semanas que faltan):")
    for anio in range(ANIO_MIN, ANIO_MAX + 1):
        tiene = sorted(se for (a, se) in boletines if a == anio)
        if not tiene:
            print(f"  {anio}: SIN BOLETINES")
            continue
        faltan = [s for s in range(1, max(tiene) + 1) if s not in tiene]
        vacias = sum(1 for r in filas if r[1] == anio and r[4] == "")
        print(f"  {anio}: {len(tiene)} boletines (SE {tiene[0]}-{tiene[-1]}); faltan {faltan or 'ninguna'}; "
              f"filas con valor vacío: {vacias}")


if __name__ == "__main__":
    main()
