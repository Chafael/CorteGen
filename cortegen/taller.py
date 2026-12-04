"""Línea de tiempo de un plan: las operaciones de la sierra en orden.

Convierte un plan en operaciones (cargar barra, ajustar el tope, cortar, tomar el
tramo final, guardar el sobrante) y en las barras con sus piezas en orden de corte,
que usa el Taller 3D. La suma de las duraciones es exactamente el tiempo T del
plan: reproduce la misma fórmula con la que se evalúa cada plan.
"""
from __future__ import annotations

from .graficas import colores_por_cliente
from .modelo import Problema
from .plan import Plan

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
