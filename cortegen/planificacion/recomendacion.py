"""Decisión posterior: J recomienda; separación normalizada elige otras alternativas."""

from dataclasses import dataclass
from decimal import Decimal
from math import dist

from .evaluacion import puntuar
from .evolucion import PESOS_BASE, Individuo, ResultadoAG


@dataclass(frozen=True)
class Alternativa:
    etiqueta: str
    individuo: Individuo
    j: Decimal
    objetivos_equivalentes: bool


def seleccionar_alternativas(resultado: ResultadoAG, pesos=PESOS_BASE) -> tuple[Alternativa, ...]:
    referencias = resultado.referencias
    candidatos = list(resultado.archivo)
    puntuaciones = {i.id: puntuar(i.evaluacion, referencias, pesos) for i in candidatos}
    if not candidatos:
        return ()

    def claves(individuo):
        return puntuaciones[individuo.id], individuo.id

    elegidos = [min(candidatos, key=claves)]
    escalas = (referencias.costo_centavos, referencias.tiempo_ms, referencias.fragmentacion)
    normalizados = {i.id: tuple(v / r for v, r in zip(i.objetivos, escalas)) for i in candidatos}
    while len(elegidos) < min(3, len(candidatos)):
        restantes = [i for i in candidatos if i.id not in {e.id for e in elegidos}]

        def orden(ind):
            separacion = min(dist(normalizados[ind.id], normalizados[e.id]) for e in elegidos)
            return -separacion, puntuaciones[ind.id], ind.id

        elegidos.append(min(restantes, key=orden))
    return tuple(
        Alternativa(
            "Recomendado" if k == 0 else f"Alternativa {k}",
            ind,
            puntuaciones[ind.id],
            any(ind.objetivos == e.objetivos for e in elegidos[:k]),
        )
        for k, ind in enumerate(elegidos)
    )
