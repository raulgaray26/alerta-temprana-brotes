#!/usr/bin/env python3
"""
Extrae los casos semanales de leptospirosis por provincia de los boletines
de Eventos Zoonóticos del MSP (Ecuador) y genera casos_leptospirosis.csv.

Uso:
    pip install requests pdfplumber
    python extraer_leptospirosis.py --prueba          # 3 PDF, muestra la tabla, no escribe CSV
    python extraer_leptospirosis.py                   # corre todos y escribe el CSV
    python extraer_leptospirosis.py --debug pdfs/X.pdf   # ver texto y tablas de un PDF
    python extraer_leptospirosis.py --inventario      # qué boletines existen, sin descargar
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
    # nombre truncado por el PDF: "MORONA SANTIAG..", "SANTO DOMINGO DE LOS TSAC.."
    if c.endswith("..") or c.endswith("\u2026"):
        pref = c.rstrip(". \u2026")
        if len(pref) >= 5:
            for nombre, pid in PROVINCIAS.items():
                if nombre.startswith(pref):
                    return pid
    # Cañar llega como CA?AR, CAA?AR, CANAR...
    if re.fullmatch(r"ca[^\W\d_]{0,2}.?ar", c) or re.fullmatch(r"ca\W{0,2}ar", c):
        return "03"
    return None


NUM = r"\d{1,3}(?:[.,]\d{3})+|\d+"   # 977, 1,006, 1.006


def _num(s):
    return int(re.sub(r"[.,]", "", s))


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
    # 1) encabezado del boletín (el más fiable). Formatos vistos:
    #    "ECUADOR 2024 SE 01-37", "ECUADOR 2023 SE 01 a 43", "ECUADOR 2026 SE 48",
    #    "Ecuador, SE 27/ 2022", "SE 1 a 25 ECUADOR 2021"
    se_enc = anio_enc = None
    tt = re.sub(r"\s+", " ", t)
    rango = r"(?:(\d{1,2})\s*(?:-|–|a|al)\s*)?"
    for pat, ia, ise in (
        (r"ECUADOR[\s,]*(20[12]\d)[\s,]*SE\.?\s*" + rango + r"(\d{1,2})\b", 1, 3),
        (r"ECUADOR[\s,]*SE\.?\s*" + rango + r"(\d{1,2})\s*/\s*(20[12]\d)", 3, 2),
        (r"\bSE\.?\s*(\d{1,2})\s*(?:-|–|a|al)\s*(\d{1,2})\s*ECUADOR[\s,]*(20[12]\d)", 3, 2),
    ):
        m = re.search(pat, tt, re.I)
        if m:
            anio_enc, se_enc = int(m.group(ia)), int(m.group(ise))
            break
    # 2) nombre del archivo; "SE-01-25_2025" es el rango SE 1 a 25 de 2025, no la semana 1
    se_nom = anio_nom = None
    m = re.search(r"(?<![A-Za-z])SEM?[-_ ]*0?1[-_](\d{1,2})[-_](20[12]\d)", nombre, re.I)
    if m:
        se_nom, anio_nom = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(r"(?<![A-Za-z])SEM?[-_ ]*(\d{1,2})(?!\d)", nombre, re.I)
        if m:
            se_nom = int(m.group(1))
        m = re.search(r"(20[12]\d)", nombre)
        if m:
            anio_nom = int(m.group(1))
    # 3) texto suelto (último recurso)
    se_txt = anio_txt = None
    m = (re.search(r"semana\s+epidemiol[oó]gica\s*(?:n[°ºo.]*\s*)?(\d{1,2})", t, re.I)
         or re.search(r"\bSE\.?\s*(\d{1,2})\b", t, re.I))
    if m:
        se_txt = int(m.group(1))
    anios = re.findall(r"\b(20[12]\d)\b", t)
    if anios:
        anio_txt = int(Counter(anios).most_common(1)[0][0])

    se = se_enc or se_nom or se_txt
    anio = anio_enc or anio_nom or anio_txt
    if se_enc and se_nom and se_enc != se_nom:
        avisos.append(f"SE distinta: encabezado={se_enc} nombre={se_nom} (se usa el encabezado)")
    if anio_enc and anio_nom and anio_enc != anio_nom:
        avisos.append(f"año distinto: encabezado={anio_enc} nombre={anio_nom} (se usa el encabezado)")
    if anio is None:
        anio = int(fecha[:4])
        avisos.append("año tomado de la fecha de publicación")
    return se, anio, avisos, se_nom


# ---------- tabla de leptospirosis ----------
def _tabla_por_anclas(page):
    """Recorta la tabla 'Prov.Domic ... Total' usando su encabezado y la fila Total como anclas.
    Sirve para el formato viejo (una columna) y el nuevo (SE 01-N | SE N | Total):
    en ambos, el ACUMULADO de la provincia es el último entero de su fila."""
    words = page.extract_words()
    # encabezados posibles: "Prov.Domic", "Prov Domic", "Provincia de Domicilio".
    # El título del gráfico también dice "por provincia de domicilio", así que se prueban todos.
    for i, w in enumerate(words):
        t = norm(w["text"])
        sig = norm(words[i + 1]["text"]) if i + 1 < len(words) else ""
        sig2 = norm(words[i + 2]["text"]) if i + 2 < len(words) else ""
        # formato 2022 (SE 23-33): "PROVINCIA | SE 01-26 | Total" sin la palabra Domicilio
        simple = t == "provincia" and sig == "se" and re.match(r"\d", sig2)
        if simple or (t.startswith("prov") and ("domic" in t or sig.startswith("domic")
                                                or (sig == "de" and sig2.startswith("domic")))):
            res = _tabla_desde_encabezado(page, words, w)
            if res:
                return res
    return None


def _tabla_desde_encabezado(page, words, hdr):
    tot = None
    for w in words:
        if (norm(w["text"]) == "total" and w["top"] > hdr["top"] + 5
                and -90 < w["x0"] - hdr["x0"] < 60 and (tot is None or w["top"] < tot["top"])):
            tot = w
    if tot is None:
        return None
    fila = sorted((w for w in words if abs(w["top"] - tot["top"]) < 3 and w["x0"] > tot["x1"]
                   and re.fullmatch(NUM, w["text"])), key=lambda w: w["x0"])
    # límite derecho: la columna 'Total' del encabezado (formato nuevo); si no existe, se agrupa por cercanía
    htot = next((w for w in words if norm(w["text"]) == "total" and abs(w["top"] - hdr["top"]) < 3
                 and w["x0"] > hdr["x0"] + 50), None)
    nums, x1 = [], tot["x1"]
    if htot is not None:
        limite = htot["x1"] + 15
        nums = [_num(w["text"]) for w in fila if w["x0"] < limite]
        x1 = max([w["x1"] for w in fila if w["x0"] < limite] or [htot["x1"]])
    else:
        previo = None
        for w in fila:
            if previo is not None and w["x0"] - previo > 60:
                break
            nums.append(_num(w["text"]))
            previo = x1 = w["x1"]
    if not nums:
        return None
    total_pdf = nums[-1]
    caja = (max(min(hdr["x0"], tot["x0"]) - 3, 0), max(hdr["top"] - 2, 0),
            min(x1 + 3, page.width), min(tot["bottom"] + 2, page.height))
    texto = page.crop(caja).extract_text() or ""

    datos, pend, sin_reconocer = {}, None, []
    for linea in texto.splitlines():
        n = norm(linea.replace("\ufffd", "n"))  # CAÑAR llega a veces como CA?AR
        if n.startswith("total"):
            break
        if pend and re.fullmatch(rf"(?:{NUM})(?:\s+(?:{NUM}))*", n):
            datos[pend], pend = _num(n.split()[-1]), None
            continue
        # una línea puede traer dos provincias ("GUAYAS 4 4 ZAMORA CHINCHIPE 3 3"): se separan
        segs = re.findall(rf"([^\d\s][^\d]*?)\s+((?:{NUM})(?:\s+(?:{NUM}))*)(?=\s|$)", n) or [(n, "")]
        for nombre, nums_txt in segs:
            nombre = nombre.strip()
            ints = [_num(x) for x in re.findall(NUM, nums_txt)]
            pid = prov_id(nombre)
            if pid:
                if ints:
                    datos[pid], pend = ints[-1], None
                else:
                    pend = pid  # nombre partido en dos líneas: el número viene en la siguiente
            elif ints and len(nombre) > 2 and not nombre.startswith("prov"):
                sin_reconocer.append(f"{nombre} {ints[-1]}")
    suma = sum(datos.values())
    # al inicio del año hay pocas provincias: se acepta con menos de 5 solo si la suma cuadra
    if not datos or (len(datos) < 5 and suma != total_pdf):
        return None
    aviso = "" if suma == total_pdf else f" | AVISO: suma {suma} != Total del PDF {total_pdf}"
    if sin_reconocer and aviso:
        aviso += f" | filas sin provincia reconocida: {sin_reconocer[:4]}"
    return datos, aviso


def _tabla_primera_semana(page):
    """Boletines de la SE 1: la tabla trae 'SE 02-52 | SE 01' del año anterior y la columna del año nuevo
    ('2025 SE 01', '2026 SE 01'). El valor que interesa es el de la última columna con ese título."""
    for tb in page.find_tables():
        filas = tb.extract()
        col = hdr_i = None
        for i, fila in enumerate(filas):
            celdas = [norm(c or "") for c in fila]
            if any(c.startswith("prov") for c in celdas) and "domic" in " ".join(celdas):
                cols = [j for j, c in enumerate(celdas) if re.fullmatch(r"20\d\d se ?0?1", c)]
                if cols:
                    col, hdr_i = cols[-1], i
                    break
        if col is None:
            continue
        datos, total = {}, None
        for fila in filas[hdr_i + 1:]:
            nombre = next((c for c in fila if c), "")
            if "\n" in nombre or len(nombre) > 32:
                continue  # texto del mapa
            celda = fila[col] if col < len(fila) else None
            valor = entero(celda) if celda else 0
            if norm(nombre).startswith("total"):
                total = valor
                break
            pid = prov_id(nombre)
            if pid and valor is not None:
                datos[pid] = valor
        if datos:
            suma = sum(datos.values())
            aviso = "" if total is None or suma == total else f" | AVISO: suma {suma} != Total del PDF {total}"
            return datos, " (columna del año nuevo)" + aviso
    return None


OTRAS_ENFERMEDADES = (r"rabia|brucelosis|mordedura|hidatid|carbunco|antrax|toxoplasm|chagas|leishmani|"
                      r"peste|dengue|chikungunya|zika|malaria|tos ferina|hanta|fiebre amarilla")


def extraer_leptospirosis(pdf, se=None):
    """Devuelve (dict provincia_id -> acumulado, info) o (None, motivo).
    Los boletines mezclan varias enfermedades con tablas 'Prov.Domic ... Total' idénticas:
    1) se buscan primero las páginas que nombran leptospirosis;
    2) si ninguna trae la tabla (boletines viejos, donde la tabla cae en otra página), se prueban las
       demás, pero NUNCA las que por su título son de otra enfermedad (rabia, brucelosis...)."""
    paginas = list(enumerate(pdf.pages, start=1))
    textos = {n: norm(p.extract_text() or "") for n, p in paginas}
    con_lepto = [(n, p) for n, p in paginas if "leptospirosis" in textos[n]]
    otras = [(n, p) for n, p in paginas if (n, p) not in con_lepto
             and not re.search(OTRAS_ENFERMEDADES, textos[n][:1500])]
    for grupo, nota in ((con_lepto, ""), (otras, " | VERIFICAR: página sin la palabra leptospirosis")):
        for npag, page in grupo:
            res = (_tabla_primera_semana(page) if se == 1 else None) or _tabla_por_anclas(page)
            if res:
                return res[0], f"pág {npag}, {len(res[0])} provincias{res[1]}{nota}"
    return None, "no se encontró la tabla Prov.Domic ... Total"


def casos_en_introduccion(texto):
    """Algunos boletines dicen en la introducción 'se han notificado/registrado N casos': sirve de control."""
    m = re.findall(r"se han (?:notificado|registrado)\s+(\d[\d.,]*)\s+casos", texto, re.I)
    return _num(m[-1]) if m else None


# ---------- depuración ----------
def _limpio(t):
    """Algunos PDF traen caracteres de control (ligaduras ti/fi) que hacen que el editor trate el .txt como binario."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "?", t or "")



def modo_debug(ruta, todas=False, salida=None):
    if salida:  # escribe en UTF-8 (la redirección > de PowerShell daña los acentos)
        with open(salida, "w", encoding="utf-8") as f:
            _stdout, sys.stdout = sys.stdout, f
            try:
                modo_debug(ruta, todas)
            finally:
                sys.stdout = _stdout
        print(f"Escrito {salida}")
        return
    with pdfplumber.open(ruta) as pdf:
        print(f"{len(pdf.pages)} páginas")
        for n, page in enumerate(pdf.pages, start=1):
            if not todas and "leptospirosis" not in norm(page.extract_text() or ""):
                continue
            print(f"\n===== PÁGINA {n} =====")
            print(_limpio(page.extract_text()))
            for k, tb in enumerate(page.find_tables()):
                print(f"--- tabla {k} ---")
                for fila in tb.extract():
                    print(_limpio(str(fila)))


# ---------- principal ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", action="store_true", help="procesa 3 PDF y muestra la tabla, sin escribir CSV")
    ap.add_argument("--debug", metavar="PDF", help="imprime texto y tablas de un PDF")
    ap.add_argument("--salida", metavar="TXT", help="con --debug, guarda el resultado en este archivo (UTF-8)")
    ap.add_argument("--todas", action="store_true", help="con --debug, imprime todas las páginas")
    ap.add_argument("--inventario", action="store_true", help="solo lista los boletines por año de subida (inventario.txt)")
    args = ap.parse_args()

    if args.debug:
        modo_debug(args.debug, args.todas, args.salida)
        return

    sesion = requests.Session()
    sesion.headers["User-Agent"] = "Mozilla/5.0 (proyecto academico UEES)"
    print("Listando boletines...")
    items = sorted(listar_boletines(sesion), key=lambda x: x["date_gmt"])
    print(f"{len(items)} PDF candidatos (2021 en adelante por fecha de subida)")
    if not items:
        sys.exit("No se encontró ningún PDF. Revisa tu conexión o abre la URL de la API en el navegador.")

    if args.inventario:
        por_anio = Counter(it["date"][:4] for it in items)
        print("PDF por año de subida:", dict(sorted(por_anio.items())))
        with open("inventario.txt", "w", encoding="utf-8") as f:
            for it in items:
                f.write(f"{it['date_gmt'][:10]}  {Path(it['source_url']).name}\n")
        print("Lista completa en inventario.txt")
        return

    if args.prueba:
        idx = sorted({0, len(items) // 2, len(items) - 1})
        items = [items[i] for i in idx]

    items = [it for it in items if not Path(it["source_url"]).name.lower().startswith("lineamiento")]
    boletines = {}  # (anio, se) -> {"cum": {...}, "fecha": ..., "id": ...}
    for it in items:
        nombre = Path(it["source_url"]).name
        fecha = it["date_gmt"]
        try:
            ruta = descargar(sesion, it)
            with pdfplumber.open(ruta) as pdf:
                texto = "\n".join((p.extract_text() or "") for p in pdf.pages[:2])
                se, anio, avisos, se_alt = detectar_se_anio(texto, nombre, fecha)
                if se is None:
                    print(f"[OMITIDO] {nombre}: no se pudo detectar la semana")
                    continue
                if not (ANIO_MIN <= anio <= ANIO_MAX):
                    print(f"[fuera de rango] {nombre}: año {anio}")
                    continue
                datos, info = extraer_leptospirosis(pdf, se)
        except Exception as e:  # un PDF dañado no debe tumbar todo
            print(f"[ERROR] {nombre}: {e}")
            continue
        if datos is None:
            print(f"[SIN TABLA] {nombre} (SE {se}/{anio}): {info}")
            continue
        intro = casos_en_introduccion(texto)
        if intro is not None and intro != sum(datos.values()):
            avisos.append(f"la introducción dice {intro} casos y la tabla suma {sum(datos.values())}: revisar")
        clave = (anio, se)
        # el encabezado a veces tiene la semana equivocada (copiado del boletín anterior):
        # si esa semana ya existe con otro contenido y la del nombre está libre, se usa la del nombre
        if clave in boletines and se_alt and se_alt != se and (anio, se_alt) not in boletines:
            if boletines[clave]["cum"] == datos:
                print(f"[duplicado] {nombre}: mismo contenido que {boletines[clave]['nombre']}, se ignora")
                continue
            avisos.append(f"la SE {se} del encabezado ya existe con otro contenido; se usa SE {se_alt} del nombre")
            se = se_alt
            clave = (anio, se)
        for a in avisos:
            print(f"[aviso] {nombre}: {a}")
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
    dudoso = set()  # (anio, se, provincia) cuyo acumulado BAJÓ respecto a la semana anterior
    for (anio, se) in sorted(boletines):
        ant = boletines.get((anio, se - 1))
        if ant and se > 1:
            for pid in TODOS_IDS:
                if boletines[(anio, se)]["cum"].get(pid, 0) < ant["cum"].get(pid, 0):
                    dudoso.add((anio, se, pid))
    for (anio, se) in sorted(boletines):
        b = boletines[(anio, se)]
        prev = boletines.get((anio, se - 1))
        fecha_iso = b["fecha"][:19] + "Z"  # date_gmt de la API, en UTC
        for pid in TODOS_IDS:
            cum = b["cum"].get(pid, 0)
            if se == 1:
                casos = cum
            elif prev is None or (anio, se, pid) in dudoso or (anio, se - 1, pid) in dudoso:
                casos = ""  # sin boletín anterior, o el acumulado bajó (dato dudoso): se deja vacío
            else:
                casos = max(cum - prev["cum"].get(pid, 0), 0)
            filas.append([pid, anio, se, "leptospirosis", casos,
                          "MSP/DNVE Eventos Zoonóticos", f"ZOO-{anio}-SE{se:02d}", fecha_iso])

    with SALIDA.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNAS)
        w.writerows(filas)

    print(f"\nEscrito {SALIDA} con {len(filas)} filas")
    if dudoso:
        print(f"ATENCIÓN: {len(dudoso)} filas con acumulado que BAJA (se dejan vacías):")
        for a_, s_, p_ in sorted(dudoso)[:40]:
            print(f"  {a_} SE{s_:02d} provincia {p_}: {boletines[(a_, s_)]['cum'].get(p_, 0)} < "
                  f"{boletines[(a_, s_ - 1)]['cum'].get(p_, 0)}")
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
