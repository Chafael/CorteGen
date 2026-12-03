"""Métodos de referencia contra los que se compara el algoritmo genético.

    - First Fit Decreasing (FFD): regla sencilla, produce un solo plan.
    - Búsqueda aleatoria: mismas claves, mismo decodificador y mismo presupuesto, sin evolución.
    - Frente exacto: programación dinámica por subconjuntos, solo para pedidos pequeños.
"""
from __future__ import annotations

import random
import time

from .decodificador import decodificar
from .dominancia import ArchivoNoDominado, domina
from .modelo import Problema, cabe, compatible
from .plan import Plan, construir_plan, secuenciar, tiempo_barra_ms

MAX_PIEZAS_EXACTO = 12


def first_fit_decreasing(problema: Problema) -> Plan:
    """Piezas de mayor a menor; cada una va a la primera barra abierta compatible donde quepa.

    Si hay que abrir una barra se toma la fuente compatible más barata (los retazos
    del inventario primero, porque ya están pagados); desempate: menor aleación,
    menor longitud e identificador.
    """
    perdida = problema.perdida_corte_mm
    existencias = {f.id: f.existencias for f in problema.inventario}
    orden = sorted(range(problema.n), key=lambda i: (-problema.piezas[i].longitud_mm, i))
    fuentes, restantes, contenido = [], [], []
    for i in orden:
        pieza = problema.piezas[i]
        barra = next(
            (j for j, r in enumerate(restantes)
             if compatible(fuentes[j], pieza) and cabe(pieza.longitud_mm, r, perdida)),
            None,
        )
        if barra is None:
            fuente = min(
                (f for f in problema.candidatas[i] if not f.es_inventario or existencias[f.id] > 0),
                key=lambda f: (f.precio_centavos, f.nivel, f.longitud_mm, f.id),
            )
            if fuente.es_inventario:
                existencias[fuente.id] -= 1
            fuentes.append(fuente)
            restantes.append(fuente.longitud_mm)
            contenido.append([])
            barra = len(fuentes) - 1
        if pieza.longitud_mm == restantes[barra]:
            restantes[barra] = 0
        else:
            restantes[barra] -= pieza.longitud_mm + perdida
        contenido[barra].append(i)
    return construir_plan(problema, list(zip(fuentes, contenido)))


def busqueda_aleatoria(problema: Problema, evaluaciones: int, semilla: int) -> dict:
    """Evalúa cromosomas al azar y conserva los vectores (C, F, T) no dominados."""
    inicio = time.perf_counter()
    rng = random.Random(semilla)
    genes = 4 * problema.n
    archivo = ArchivoNoDominado()
    for _ in range(evaluaciones):
        archivo.agregar(decodificar(problema, [rng.random() for _ in range(genes)]).objetivos)
    return {
        "frente": archivo.frente(),
        "evaluaciones": evaluaciones,
        "tiempo_computo_s": time.perf_counter() - inicio,
    }


def frente_exacto(problema: Problema) -> list[tuple[int, int, int]]:
    """Frente de Pareto exacto de (C, F, T) para pedidos de hasta MAX_PIEZAS_EXACTO piezas.

    Recorre todos los subconjuntos de piezas. Para cada subconjunto calcula las
    formas de cortarlo en una sola barra (cada fuente compatible) y las combina
    con el frente del resto. Cuando hay retazos, cada punto lleva además cuántos
    usó de cada uno, para no gastar más de los que existen.
    """
    n = problema.n
    if n > MAX_PIEZAS_EXACTO:
        raise ValueError(f"El frente exacto solo se calcula hasta {MAX_PIEZAS_EXACTO} piezas.")
    inventario = problema.inventario
    posicion = {f.id: k for k, f in enumerate(inventario)}
    tope = tuple(f.existencias for f in inventario)
    ceros = (0,) * len(inventario)

    # Opciones de una sola barra para cada subconjunto (máscara de bits).
    opciones: dict[int, list[tuple]] = {}
    for mascara in range(1, 1 << n):
        grupo = [problema.piezas[i] for i in range(n) if mascara >> i & 1]
        longitudes = [p.longitud_mm for p in grupo]
        archivo = ArchivoNoDominado()
        for fuente in problema.fuentes:
            if not all(compatible(fuente, p) for p in grupo):
                continue
            resultado = secuenciar(fuente.longitud_mm, longitudes, problema.perdida_corte_mm)
            if resultado is None:
                continue
            _, _, cortes, ajustes, sobrante = resultado
            uso = list(ceros)
            if fuente.es_inventario:
                uso[posicion[fuente.id]] = 1
            archivo.agregar((fuente.precio_centavos, 1 if sobrante > 0 else 0,
                             tiempo_barra_ms(problema, cortes, ajustes), *uso))
        if archivo.puntos:
            opciones[mascara] = archivo.frente()

    frentes: dict[int, list[tuple]] = {0: [(0, 0, 0, *ceros)]}
    for mascara in range(1, 1 << n):
        menor_bit = mascara & -mascara
        archivo = ArchivoNoDominado()
        # Subconjuntos que contienen la pieza de menor índice: esa pieza tiene que
        # ir en alguna barra, y así no se repiten particiones.
        resto = mascara ^ menor_bit
        sub = resto
        while True:
            grupo = sub | menor_bit
            if grupo in opciones:
                for uno in opciones[grupo]:
                    for otro in frentes[mascara ^ grupo]:
                        punto = tuple(x + y for x, y in zip(uno, otro))
                        if all(u <= t for u, t in zip(punto[3:], tope)):
                            archivo.agregar(punto)
            if sub == 0:
                break
            sub = (sub - 1) & resto
        frentes[mascara] = archivo.frente()

    final = ArchivoNoDominado()
    for punto in frentes[(1 << n) - 1]:
        final.agregar(punto[:3])
    return final.frente()


def cobertura(a: list[tuple], b: list[tuple]) -> float | None:
    """Fracción de los puntos de B dominados por algún punto de A. None si B está vacío."""
    if not b:
        return None
    return sum(1 for q in b if any(domina(p, q) for p in a)) / len(b)
