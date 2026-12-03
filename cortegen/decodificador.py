"""Decodificador: convierte un cromosoma de claves reales en un plan de corte válido.

Cromosoma: x = [p_1..p_N, a_1..a_N, m_1..m_N, s_1..s_N], todas las claves en [0, 1).
    p_i  orden: cuándo se intenta colocar la pieza i (prioridad ascendente)
    a_i  barra: elige una barra abierta compatible donde quepa, o abrir una nueva
    m_i  material: al abrir una barra, elige la aleación entre la pedida y las mejores
    s_i  presentación: al abrir, elige la longitud comercial o un retazo del inventario

Cualquier vector de claves produce un plan que completa el pedido, respeta la
calidad mínima de cada pieza y no usa más retazos de los que hay. Por eso el
cruce y la mutación nunca generan individuos inválidos.
"""
from __future__ import annotations

from .modelo import Problema, cabe, compatible
from .plan import Plan, construir_plan

FAMILIAS = ("p", "a", "m", "s")


def elegir(clave: float, opciones: int) -> int:
    """Índice de la opción que señala una clave en [0,1) cuando hay `opciones` posibles."""
    return min(int(clave * opciones), opciones - 1)


def decodificar(problema: Problema, claves: list[float]) -> Plan:
    """Construye el plan a partir de las claves."""
    n = problema.n
    if len(claves) != 4 * n:
        raise ValueError(f"Se esperaban {4 * n} claves y llegaron {len(claves)}.")
    prioridad, asignacion, material, presentacion = (claves[k * n:(k + 1) * n] for k in range(4))
    perdida = problema.perdida_corte_mm
    existencias = {f.id: f.existencias for f in problema.inventario}

    orden = sorted(range(n), key=lambda i: (prioridad[i], i))
    fuentes, restantes, contenido = [], [], []

    for i in orden:
        pieza = problema.piezas[i]
        longitud = pieza.longitud_mm

        # Opciones: barras abiertas compatibles donde cabe (en orden de creación) y, al final, abrir otra.
        opciones = [
            j for j, r in enumerate(restantes)
            if compatible(fuentes[j], pieza) and cabe(longitud, r, perdida)
        ]
        total_opciones = len(opciones) + 1
        eleccion = elegir(asignacion[i], total_opciones)

        if eleccion < len(opciones):
            barra = opciones[eleccion]
        else:
            disponibles = [
                f for f in problema.candidatas[i]
                if not f.es_inventario or existencias[f.id] > 0
            ]
            aleaciones = sorted({f.aleacion for f in disponibles}, key=lambda a: (problema.materiales[a], a))
            aleacion = aleaciones[elegir(material[i], len(aleaciones))]
            presentaciones = [f for f in disponibles if f.aleacion == aleacion]
            fuente = presentaciones[elegir(presentacion[i], len(presentaciones))]
            if fuente.es_inventario:
                existencias[fuente.id] -= 1
            fuentes.append(fuente)
            restantes.append(fuente.longitud_mm)
            contenido.append([])
            barra = len(fuentes) - 1

        sin_corte = longitud == restantes[barra]
        restantes[barra] = 0 if sin_corte else restantes[barra] - longitud - perdida
        contenido[barra].append(i)

    return construir_plan(problema, list(zip(fuentes, contenido)))

