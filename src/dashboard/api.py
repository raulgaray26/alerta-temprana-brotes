"""API del dashboard. Lee alertas de Kafka y artefactos de HDFS; no calcula riesgo propio."""

import asyncio
import csv
import json
import os
import threading
import time
from collections import Counter, deque
from contextlib import asynccontextmanager
from pathlib import Path

import requests
from confluent_kafka import TIMESTAMP_NOT_AVAILABLE, Consumer
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.common import calendario
from src.producers.replay import Replay

RAIZ = Path(__file__).resolve().parents[2]
CURADO = RAIZ / "data/curado"
KAFKA = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
WEBHDFS = os.environ.get("WEBHDFS_URL", "http://hdfs-namenode:9870/webhdfs/v1")
TOPICOS = ("casos-reportados", "clima", "alertas-riesgo")


def semana(indice):
    if indice is None:
        return None
    anio, n = calendario.de_indice(indice)
    desde, hasta = calendario.rango(anio, n)
    return dict(indice=indice, anio=anio, semana=n, desde=desde.isoformat(), hasta=hasta.isoformat())


class Estado:
    """Lo que el dashboard sabe: alertas de la corrida actual y contadores de mensajes."""

    def __init__(self):
        self.candado = threading.Lock()
        self.version = 0
        self.conteo = Counter()
        self.ultimos = deque(maxlen=40)
        self.alertas = {}
        self.inicio_ms = 0  # alertas anteriores a este instante pertenecen a otra corrida
        self.kafka_ok = False

    def limpiar(self):
        with self.candado:
            self.alertas.clear()
            self.ultimos.clear()
            self.conteo.clear()
            self.inicio_ms = int(time.time() * 1000)
            self.version += 1

    def recibir(self, mensaje):
        tipo, marca = mensaje.timestamp()
        if tipo != TIMESTAMP_NOT_AVAILABLE and marca < self.inicio_ms:
            return
        try:
            e = json.loads(mensaje.value())
            indice = calendario.a_indice(e["anio"], e["semana_epi"])
        except (ValueError, KeyError, TypeError):
            return
        topico = mensaje.topic()
        with self.candado:
            self.conteo[topico] += 1
            self.ultimos.appendleft(dict(
                n=self.conteo.total(), topico=topico, hora=marca, provincia_id=e["provincia_id"], anio=e["anio"],
                semana=e["semana_epi"], enfermedad=e.get("enfermedad"), casos=e.get("casos_semana"),
                lluvia=e.get("lluvia_mm"), probabilidad=e.get("probabilidad_brote"), nivel=e.get("nivel_riesgo"),
                horizonte=e.get("horizonte_semanas"), event_id=e.get("event_id")))
            if topico == "alertas-riesgo":
                self.alertas[e["enfermedad"], indice, e["provincia_id"], e["horizonte_semanas"]] = e
            self.version += 1

    def escuchar(self):
        consumidor = Consumer({"bootstrap.servers": KAFKA, "group.id": f"dashboard-{time.time_ns()}",
                               "auto.offset.reset": "earliest", "enable.auto.commit": False})
        consumidor.subscribe(list(TOPICOS))
        while True:
            m = consumidor.poll(1.0)
            if m is None:
                continue
            if m.error():
                self.kafka_ok = False
                time.sleep(1)
                continue
            self.kafka_ok = True
            self.recibir(m)


def leer_csv(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


PROVINCIAS = {p["provincia_id"]: dict(id=p["provincia_id"], nombre=p["provincia_nombre"], poblacion=int(p["poblacion"]),
                                      densidad=float(p["densidad_hab_km2"])) for p in leer_csv(CURADO / "provincias.csv")}
CASOS, LLUVIA, AGUA = {}, {}, {}
for archivo in CURADO.glob("casos_*.csv"):
    for f in leer_csv(archivo):
        if f["casos_semana"] != "":
            CASOS[f["enfermedad"], f["provincia_id"], calendario.a_indice(int(f["anio"]), int(f["semana_epi"]))] = int(f["casos_semana"])
if (CURADO / "clima.csv").exists():
    for f in leer_csv(CURADO / "clima.csv"):
        i = calendario.a_indice(int(f["anio"]), int(f["semana_epi"]))
        LLUVIA[f["provincia_id"], i] = float(f["lluvia_mm"])
        if f.get("agua_pct"):
            AGUA[f["provincia_id"], i] = float(f["agua_pct"])

estado = Estado()
replay: Replay = None
_hdfs = {}


def hdfs_json(ruta):
    """Artefactos pequeños de HDFS por WebHDFS; se guardan 60 s en memoria."""
    if ruta in _hdfs and time.time() - _hdfs[ruta][0] < 60:
        return _hdfs[ruta][1]
    try:
        r = requests.get(f"{WEBHDFS}{ruta}", params={"op": "OPEN"}, timeout=10)
        valor = r.json() if r.ok else None
    except (requests.RequestException, ValueError):
        valor = None
    if valor is not None:
        _hdfs[ruta] = (time.time(), valor)
    return valor


@asynccontextmanager
async def vida(_):
    global replay
    replay = Replay(KAFKA)
    threading.Thread(target=estado.escuchar, daemon=True).start()
    yield


app = FastAPI(title="Alerta temprana de brotes", lifespan=vida)


def tope():
    # Tras reiniciar pueden llegar alertas rezagadas de la corrida anterior: no adelantan el reloj.
    return replay.semana_publicada + 1 if replay.semana_publicada is not None else float("inf")


def alertas_de(enfermedad, provincia=None):
    """Alertas vigentes de una enfermedad, por (semana, provincia, horizonte), sin las rezagadas."""
    t = tope()
    with estado.candado:
        return {k[1:]: v for k, v in estado.alertas.items()
                if k[0] == enfermedad and k[1] <= t and (provincia is None or k[2] == provincia)}


def emision_actual(enfermedad):
    return max((i for i, _, _ in alertas_de(enfermedad)), default=None)


def resumen():
    emision = semana(emision_actual("dengue"))  # fuera del candado: emision_actual lo toma por su cuenta
    with estado.candado:
        return dict(
            version=estado.version, conteo={t: estado.conteo[t] for t in TOPICOS}, ultimos=list(estado.ultimos)[:14],
            kafka=estado.kafka_ok, emision=emision,
            replay=dict(estado=replay.estado, posicion=replay.posicion, total=len(replay.semanas), velocidad=replay.velocidad,
                        semana=semana(replay.semana_publicada), ultima=semana(replay.semanas[-1] if replay.semanas else None)))


@app.get("/api/estado")
def ver_estado():
    return resumen()


@app.get("/api/eventos")
async def eventos():
    async def flujo():
        previa = None
        while True:
            r = resumen()
            firma = (r["version"], r["replay"]["estado"], r["replay"]["posicion"], r["replay"]["velocidad"])
            if firma != previa:
                previa = firma
                yield f"data: {json.dumps(r, ensure_ascii=False)}\n\n"
            else:
                yield ": activo\n\n"
            await asyncio.sleep(0.7)
    return StreamingResponse(flujo(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


class Orden(BaseModel):
    accion: str
    velocidad: float | None = None


@app.post("/api/replay")
def mandar(orden: Orden):
    if orden.velocidad is not None:
        replay.cambiar_velocidad(orden.velocidad)
    if orden.accion == "iniciar":
        if replay.posicion in (0, len(replay.semanas)):
            estado.limpiar()
        replay.iniciar()
    elif orden.accion == "pausar":
        replay.pausar()
    elif orden.accion == "reiniciar":
        replay.reiniciar()
        estado.limpiar()
    elif orden.accion != "velocidad":
        raise HTTPException(422, "Acción desconocida")
    return resumen()


@app.get("/api/provincias")
def provincias():
    return list(PROVINCIAS.values())


@app.get("/api/mapa")
def mapa():
    return Response((CURADO / "provincias.geojson").read_text(encoding="utf-8"), media_type="application/geo+json")


@app.get("/api/tablero")
def tablero(enfermedad: str = "dengue"):
    alertas = alertas_de(enfermedad)
    actual = max((i for i, _, _ in alertas), default=None)
    vp = fp = fn = vn = 0
    for (i, p, h), a in alertas.items():
        real = CASOS.get((enfermedad, p, i + h))
        # Solo cuenta lo que el replay ya reveló.
        if real is None or actual is None or i + h >= actual or a.get("umbral_casos") is None:
            continue
        brote, aviso = real > a["umbral_casos"], a["nivel_riesgo"] == "alto"
        vp, fp, fn, vn = vp + (brote and aviso), fp + (aviso and not brote), fn + (brote and not aviso), vn + (not brote and not aviso)
    filas = []
    for h in (2, 3, 4):
        for p in PROVINCIAS:
            a = alertas.get((actual, p, h))
            if a:
                previas = [alertas[k]["probabilidad_brote"] if (k := (j, p, h)) in alertas else None for j in range(actual - 7, actual + 1)]
                filas.append(dict(provincia_id=p, horizonte=h, probabilidad=a["probabilidad_brote"], nivel=a["nivel_riesgo"],
                                  umbral=a.get("umbral_casos"), casos=CASOS.get((enfermedad, p, actual - 1)),
                                  lluvia=LLUVIA.get((p, actual - 1)), agua=AGUA.get((p, actual - 1)),
                                  objetivo=semana(actual + h), modelo=a["version_modelo"], previas=previas))
    return dict(enfermedad=enfermedad, emision=semana(actual), alertas=filas, aciertos=dict(vp=vp, fp=fp, fn=fn, vn=vn),
                enfermedades=sorted({k[0] for k in CASOS}))


@app.get("/api/serie")
def serie(provincia: str, enfermedad: str = "dengue", semanas: int = 104):
    if provincia not in PROVINCIAS:
        raise HTTPException(404, "Provincia desconocida")
    alertas = alertas_de(enfermedad, provincia)
    actual = max((i for i, _, _ in alertas), default=calendario.a_indice(2025, 1))
    canal = {(c["semana_epi"], c["anio_canal"]): c["umbral"] for c in (hdfs_json("/models/canal.json") or [])
             if c["provincia_id"] == provincia and c["enfermedad"] == enfermedad}
    puntos = []
    for i in range(max(calendario.a_indice(2021, 1), actual - semanas), actual + 5):
        s = semana(i)
        conocido = i < actual
        u = canal.get((s["semana"], min(s["anio"], 2025)))
        puntos.append(dict(**s, casos=CASOS.get((enfermedad, provincia, i)) if conocido else None,
                           lluvia=LLUVIA.get((provincia, i)) if conocido else None, umbral=round(u, 1) if u is not None else None))
    return dict(provincia=PROVINCIAS[provincia], actual=semana(actual), puntos=puntos)


@app.get("/api/modelo")
def modelo():
    m = hdfs_json("/models/manifiesto.json")
    if m is None:
        raise HTTPException(503, "El modelo todavía se está entrenando")
    return m


WEB = RAIZ / "web"
if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{ruta:path}")
    def web(ruta: str):
        archivo = (WEB / ruta).resolve()
        return FileResponse(archivo if ruta and archivo.is_file() and archivo.is_relative_to(WEB) else WEB / "index.html",
                            headers={"Cache-Control": "no-cache"})
