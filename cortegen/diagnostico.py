"""Diagnóstico de los operadores genéticos.

Con claves aleatorias, el significado de a_i, m_i y s_i depende de qué barras
existen cuando llega la pieza, así que un hijo puede parecerse poco a sus
padres. Este módulo mide ese efecto en lugar de suponerlo. No forma parte del
presupuesto de evaluaciones del algoritmo.
"""
from __future__ import annotations

import random

from .decodificador import decodificar
from .modelo import Problema
from .nsga2 import cruce_uniforme
from .plan import Plan, firma_fisica


def _grupos(plan: Plan) -> set:
    """Conjunto de barras del plan, cada una como (fuente, medidas ordenadas)."""
    return {(b.fuente.id, tuple(sorted(p.longitud_mm for p in b.piezas))) for b in plan.barras}


def medir_operadores(problema: Problema, muestras: int = 500, semilla: int = 0) -> dict:
    """Mide, sobre cromosomas al azar:

    - qué fracción de las mutaciones de un gen cambia el plan físico;
    - qué fracción de las barras de un hijo ya existía en alguno de sus padres.
    """
    rng = random.Random(semilla)
    genes = 4 * problema.n
    mutaciones_con_efecto = 0
    herencia = 0.0
    for _ in range(muestras):
        padre_a = [rng.random() for _ in range(genes)]
        padre_b = [rng.random() for _ in range(genes)]
        plan_a, plan_b = decodificar(problema, padre_a), decodificar(problema, padre_b)

        mutado = list(padre_a)
        mutado[rng.randrange(genes)] = rng.random()
        if firma_fisica(decodificar(problema, mutado)) != firma_fisica(plan_a):
            mutaciones_con_efecto += 1

        hijo, _ = cruce_uniforme(padre_a, padre_b, rng)
        barras_hijo = _grupos(decodificar(problema, hijo))
        herencia += len(barras_hijo & (_grupos(plan_a) | _grupos(plan_b))) / len(barras_hijo)
    return {
        "muestras": muestras,
        "mutaciones_que_cambian_el_plan": mutaciones_con_efecto / muestras,
        "barras_del_hijo_heredadas_de_los_padres": herencia / muestras,
    }
