"""Datos para el Taller 3D: cortar a mano, barra por barra, el plan elegido.

El visor recibe las barras del plan con sus piezas en el orden de corte (el mismo
que usa la hoja de corte y el Taller en vivo). El usuario mueve una línea sobre la
barra, la línea aparece al mismo tiempo en la escena 3D y, al aceptar, se hace el
corte con la pérdida del disco. La regla de corte es la del modelo:
una pieza de largo l sale de un tramo r si l == r (sin corte) o si l + k <= r.
"""
from __future__ import annotations

import json
from pathlib import Path

from .graficas import colores_por_cliente
from .modelo import Problema
from .plan import Plan
from .taller import linea_de_tiempo

PLANTILLA = Path(__file__).resolve().parent / "web" / "taller3d.html"


def datos_3d(problema: Problema, plan: Plan, titulo: str, automatico: bool = False) -> dict:
    """JSON que necesita el visor: barras con sus piezas, clientes con su color y la pérdida por corte.

    Con `automatico` el visor empieza a cortar solo en cuanto se abre.
    """
    barras, _ = linea_de_tiempo(problema, plan)
    colores = colores_por_cliente(problema.clientes)
    totales = {c: 0 for c in problema.clientes}
    for barra in plan.barras:
        for pieza in barra.piezas:
            totales[pieza.cliente] += 1
    return {
        "titulo": titulo,
        "automatico": automatico,
        "perdida": problema.perdida_corte_mm,
        "clientes": [{"nombre": c, "color": colores[c], "total": totales[c]} for c in problema.clientes],
        "barras": barras,
    }


def html_taller3d(datos: dict) -> str:
    plantilla = PLANTILLA.read_text(encoding="utf-8")
    return plantilla.replace("__DATOS__", json.dumps(datos, ensure_ascii=False))
