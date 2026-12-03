"""Datos para el Taller en vivo: la simulación animada de la sierra.

Convierte un plan en una línea de tiempo de operaciones (cargar barra, ajustar
el tope, cortar, tomar el tramo final, guardar el sobrante). La suma de las
duraciones es exactamente el tiempo T del plan, así que la animación no inventa
nada: reproduce la misma fórmula con la que se evalúa cada plan.
"""
from __future__ import annotations

import json
from pathlib import Path

from .graficas import colores_por_cliente
from .modelo import Problema
from .plan import Plan

PLANTILLA = Path(__file__).resolve().parent / "web" / "taller.html"


def linea_de_tiempo(problema: Problema, plan: Plan) -> tuple[list[dict], list[dict]]:
    """Devuelve (barras, eventos) con tiempos en segundos.

    Cada evento tiene inicio t0, fin t1, tipo, barra y pieza (índices dentro del plan).
    """
    carga = problema.t_carga_ms / 1000
    corte = problema.t_corte_ms / 1000
    ajuste = problema.t_ajuste_ms / 1000
    perdida = problema.perdida_corte_mm
    colores = colores_por_cliente(problema.clientes)

    barras, eventos, reloj = [], [], 0.0

    def agregar(tipo: str, duracion: float, barra: int, pieza: int | None, texto: str) -> None:
        nonlocal reloj
        eventos.append({"t0": round(reloj, 3), "t1": round(reloj + duracion, 3), "tipo": tipo,
                        "barra": barra, "pieza": pieza, "texto": texto})
        reloj += duracion

    for b, barra in enumerate(plan.barras):
        fuente = barra.fuente
        piezas, posicion = [], 0
        for k, pieza in enumerate(barra.piezas):
            sin_corte = barra.ultima_sin_corte and k == len(barra.piezas) - 1
            piezas.append({"id": pieza.id_pieza, "cliente": pieza.cliente, "color": colores[pieza.cliente],
                           "longitud": pieza.longitud_mm, "inicio": posicion, "corte": not sin_corte})
            posicion += pieza.longitud_mm + (0 if sin_corte else perdida)
        barras.append({
            "etiqueta": barra.etiqueta, "fuente": fuente.id, "inventario": fuente.es_inventario,
            "aleacion": fuente.aleacion, "perfil": fuente.perfil, "longitud": fuente.longitud_mm,
            "precio": fuente.precio_centavos / 100, "piezas": piezas,
            "sobrante": barra.sobrante_mm, "inicio_sobrante": fuente.longitud_mm - barra.sobrante_mm,
        })

        origen = "retazo del inventario" if fuente.es_inventario else "barra comprada"
        agregar("carga", carga, b, None, f"Cargando {origen} {fuente.id} ({fuente.aleacion}, {fuente.longitud_mm} mm)")
        medida = None
        for k, pieza in enumerate(barra.piezas):
            if not piezas[k]["corte"]:
                agregar("toma", 0, b, k, f"{pieza.id_pieza} usa el tramo final completo, sin corte")
                continue
            if pieza.longitud_mm != medida:
                agregar("ajuste", ajuste, b, k, f"Ajustando el tope a {pieza.longitud_mm} mm")
                medida = pieza.longitud_mm
            agregar("corte", corte, b, k, f"Cortando {pieza.id_pieza} ({pieza.longitud_mm} mm) para {pieza.cliente}")
        if barra.sobrante_mm > 0:
            agregar("sobrante", 0, b, None, f"Guardando sobrante de {barra.sobrante_mm} mm en el estante")
    return barras, eventos


def datos_simulacion(problema: Problema, carriles: list[tuple[str, Plan]]) -> dict:
    """Arma el JSON que dibuja la animación. `carriles` es una lista de (nombre, plan)."""
    colores = colores_por_cliente(problema.clientes)
    totales = {c: 0 for c in problema.clientes}
    for pieza in problema.piezas:
        totales[pieza.cliente] += 1
    salida = {
        "clientes": [{"nombre": c, "color": colores[c], "total": totales[c]} for c in problema.clientes],
        "largo_max": max(f.longitud_mm for f in problema.fuentes),
        "perdida": problema.perdida_corte_mm,
        "carriles": [],
    }
    for nombre, plan in carriles:
        barras, eventos = linea_de_tiempo(problema, plan)
        salida["carriles"].append({
            "nombre": nombre, "barras": barras, "eventos": eventos,
            "T": plan.tiempo_ms / 1000, "C": plan.costo_centavos / 100, "F": plan.sobrantes,
            "merma": plan.perdida_mm,
        })
    if len(carriles) == 2:
        (nombre_a, a), (nombre_b, b) = carriles
        salida["resumen"] = _resumen_carrera(nombre_a, a, nombre_b, b)
    return salida


def _resumen_carrera(nombre_a: str, a: Plan, nombre_b: str, b: Plan) -> str:
    partes = []
    diferencia_t = (b.tiempo_ms - a.tiempo_ms) / 1000
    if diferencia_t > 0:
        partes.append(f"{nombre_a} terminó {diferencia_t:g} s antes")
    elif diferencia_t < 0:
        partes.append(f"{nombre_b} terminó {-diferencia_t:g} s antes")
    else:
        partes.append("Los dos terminaron al mismo tiempo")
    diferencia_c = (b.costo_centavos - a.costo_centavos) / 100
    if diferencia_c:
        partes.append(f"{'ahorró' if diferencia_c > 0 else 'gastó'} ${abs(diferencia_c):,.0f} "
                      f"{'' if diferencia_c > 0 else 'más '}en material")
    diferencia_f = b.sobrantes - a.sobrantes
    if diferencia_f:
        partes.append(f"guardó {abs(diferencia_f)} sobrantes {'menos' if diferencia_f > 0 else 'más'}")
    return ", ".join(partes) + "."


def html_taller(datos: dict) -> str:
    plantilla = PLANTILLA.read_text(encoding="utf-8")
    return plantilla.replace("__DATOS__", json.dumps(datos, ensure_ascii=False))
