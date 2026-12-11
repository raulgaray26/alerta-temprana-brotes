"""Calendario epidemiológico del MSP (semanas domingo–sábado, regla MMWR/CDC).

La semana 1 es la que contiene el 4 de enero. Se contrastó con las gacetas: la SE 45 de
2026 cierra el 14/11/2026 y tanto 2020 como 2025 tienen 53 semanas.
Para sumar o restar semanas usar siempre el índice: evita errores al cambiar de año.
"""

from datetime import date, timedelta

BASE = date(2019, 12, 29)  # domingo de la SE 1 de 2020: índice 0


def inicio_anio(anio):
    """Domingo en que empieza la SE 1 del año epidemiológico."""
    cuatro = date(anio, 1, 4)
    return cuatro - timedelta(days=(cuatro.weekday() + 1) % 7)


def semanas_del_anio(anio):
    return (inicio_anio(anio + 1) - inicio_anio(anio)).days // 7


def a_indice(anio, semana):
    if not 1 <= semana <= semanas_del_anio(anio):
        raise ValueError(f"La SE {semana} no existe en {anio}")
    return (inicio_anio(anio) - BASE).days // 7 + semana - 1


def de_indice(indice):
    """Índice -> (anio, semana_epi)."""
    return de_fecha(BASE + timedelta(weeks=indice))


def de_fecha(dia):
    anio = dia.year + 1 if dia >= inicio_anio(dia.year + 1) else dia.year
    if dia < inicio_anio(anio):
        anio -= 1
    return anio, (dia - inicio_anio(anio)).days // 7 + 1


def rango(anio, semana):
    """Domingo y sábado de una semana epidemiológica."""
    inicio = inicio_anio(anio) + timedelta(weeks=semana - 1)
    return inicio, inicio + timedelta(days=6)
