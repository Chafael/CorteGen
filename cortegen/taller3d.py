"""Datos para el Taller 3D: el plan aceptado se corta solo, barra por barra.

El visor recibe las barras del plan con sus piezas en el orden de corte (el mismo
que usa la hoja de corte). Cada corte descuenta la pérdida del disco, con la regla
del modelo: una pieza de largo l sale de un tramo r si l == r (sin corte) o si
l + k <= r. Al final se ven todas las barras ya cortadas, una por fila.
"""
from __future__ import annotations

import json
from pathlib import Path

from .graficas import colores_por_cliente
from .modelo import Problema
from .plan import Plan
from .taller import linea_de_tiempo

PLANTILLA = Path(__file__).resolve().parent / "web" / "taller3d.html"


def datos_3d(problema: Problema, plan: Plan, titulo: str) -> dict:
    """JSON que necesita el visor: barras con sus piezas en orden de corte y la pérdida por corte.

    Cada pieza lleva el color de su medida, el mismo que usa el dibujo del plan, para que la
    vista 3D y la gráfica se lean igual.
    """
    barras, _ = linea_de_tiempo(problema, plan)
    medidas = sorted({p["longitud"] for b in barras for p in b["piezas"]}, reverse=True)
    colores = colores_por_cliente([f"{m} mm" for m in medidas])
    for barra in barras:
        for pieza in barra["piezas"]:
            pieza["color"] = colores[f"{pieza['longitud']} mm"]
    return {
        "titulo": titulo,
        "perdida": problema.perdida_corte_mm,
        "medidas": [{"medida": m, "color": colores[f"{m} mm"]} for m in medidas],
        "barras": barras,
    }


def html_taller3d(datos: dict) -> str:
    plantilla = PLANTILLA.read_text(encoding="utf-8")
    return plantilla.replace("__DATOS__", json.dumps(datos, ensure_ascii=False))
