"""Replay histórico: publica clima y casos semana a semana, como si llegaran en vivo.

Un reloj común coordina a los dos productores. `velocidad` son los segundos reales por
semana epidemiológica. Se usa desde el dashboard o por consola:

    python -m src.producers.replay --velocidad 3
"""

import argparse
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from datetime import time as hora
from pathlib import Path

from confluent_kafka import Producer
from jsonschema import Draft202012Validator

from src.common import calendario
from src.producers import cases, climate

RAIZ = Path(__file__).resolve().parents[2]
INICIO = calendario.a_indice(2025, 1)  # la prueba empieza donde termina el entrenamiento


class Replay:
    def __init__(self, servidores, carpeta=RAIZ / "data/curado"):
        self.productor = Producer({"bootstrap.servers": servidores, "linger.ms": 20})
        self.validadores = {
            t: Draft202012Validator(json.loads((RAIZ / f"contracts/{t}.schema.json").read_text(encoding="utf-8")))
            for t in (cases.TOPICO, climate.TOPICO)
        }
        self.datos = {}
        for modulo, filas in ((climate, climate.leer(carpeta / "clima.csv")), (cases, cases.leer(carpeta))):
            for f in filas:
                i = calendario.a_indice(f["anio"], f["semana_epi"])
                self.datos.setdefault(i, {}).setdefault(modulo, []).append(f)
        # Solo semanas con ambas fuentes.
        self.semanas = sorted(i for i, d in self.datos.items() if i >= INICIO and len(d) == 2)
        self.posicion, self.estado, self.velocidad = 0, "detenido", 3.0
        self.invalidos = 0
        self._candado, self._despertar = threading.RLock(), threading.Event()
        threading.Thread(target=self._ciclo, daemon=True).start()

    @property
    def semana_publicada(self):
        return self.semanas[self.posicion - 1] if self.posicion else None

    def publicar(self, indice):
        anio, semana = calendario.de_indice(indice)
        cierre = calendario.rango(anio, semana)[1] + timedelta(days=5)
        disponible = datetime.combine(cierre, hora(12), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for modulo, filas in self.datos[indice].items():
            for f in filas:
                clave, e = modulo.evento(f, disponible)
                if not self.validadores[modulo.TOPICO].is_valid(e):
                    self.invalidos += 1
                    continue
                self.productor.produce(modulo.TOPICO, key=clave, value=json.dumps(e, ensure_ascii=False))
        self.productor.flush(15)

    def iniciar(self):
        with self._candado:
            if self.posicion >= len(self.semanas):
                self.posicion = 0
            self.estado = "corriendo"
        self._despertar.set()

    def pausar(self):
        self.estado = "pausado" if self.estado == "corriendo" else self.estado

    def reiniciar(self):
        with self._candado:
            self.posicion, self.estado = 0, "detenido"

    def cambiar_velocidad(self, segundos):
        self.velocidad = min(30.0, max(0.0, float(segundos)))
        self._despertar.set()

    def _ciclo(self):
        while True:
            if self.estado != "corriendo":
                self._despertar.wait(0.5)
                self._despertar.clear()
                continue
            with self._candado:
                if self.estado == "corriendo" and self.posicion < len(self.semanas):
                    self.publicar(self.semanas[self.posicion])
                    self.posicion += 1
                if self.posicion >= len(self.semanas):
                    self.estado = "terminado"
            if self.velocidad:
                self._despertar.wait(self.velocidad)
                self._despertar.clear()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--velocidad", type=float, default=3)
    a = p.parse_args()
    r = Replay(os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"))
    r.cambiar_velocidad(a.velocidad)
    r.iniciar()
    while r.estado != "terminado":
        time.sleep(1)
        print(f"{r.posicion}/{len(r.semanas)} semanas", end="\r", flush=True)
