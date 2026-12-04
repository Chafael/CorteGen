"""Escenarios de demostración y generación aleatoria de pedidos."""
from __future__ import annotations

import json
import random
from pathlib import Path

from .modelo import ErrorDeValidacion, _entero, _texto, cabe, crear_problema

RUTA_ESCENARIOS = Path(__file__).resolve().parent.parent / "datos" / "escenarios.json"
RUTA_ALMACEN = Path(__file__).resolve().parent.parent / "datos" / "almacen.json"


def cargar_datos() -> dict:
    with open(RUTA_ESCENARIOS, encoding="utf-8") as archivo:
        return json.load(archivo)


def cargar_almacen() -> dict:
    """Almacén con el que arranca la app: calidades, barras que se pueden comprar y retazos."""
    with open(RUTA_ALMACEN, encoding="utf-8") as archivo:
        return json.load(archivo)


def tuplas_de_escenario(escenario: dict) -> dict:
    """Pasa un escenario del JSON a las tuplas que recibe crear_problema."""
    return {
        "materiales": [(m["aleacion"], m["nivel"]) for m in escenario["materiales"]],
        "catalogo": [(c["id"], c["perfil"], c["aleacion"], c["longitud_mm"], c["precio_mxn"])
                     for c in escenario["catalogo"]],
        "inventario": [(r["id"], r["perfil"], r["aleacion"], r["longitud_mm"], r["cantidad"])
                       for r in escenario["inventario"]],
        "renglones": [(p["cliente"], p["perfil"], p["longitud_mm"], p["cantidad"], p["aleacion_minima"],
                       p["precio_venta_mxn"]) for p in escenario["pedido"]],
    }


def problema_de_escenario(escenario: dict, parametros: dict):
    return crear_problema(
        **tuplas_de_escenario(escenario),
        perdida_corte_mm=parametros["perdida_por_corte_mm"],
        t_carga_s=parametros["tiempo_carga_s"],
        t_corte_s=parametros["tiempo_corte_s"],
        t_ajuste_s=parametros["tiempo_ajuste_s"],
        tarifa_maquina_mxn_h=parametros["tarifa_maquina_mxn_h"],
    )


def generar_pedido(
    materiales: list[tuple],
    catalogo: list[tuple],
    lineas: int,
    longitud_min: int,
    longitud_max: int,
    cantidad_min: int,
    cantidad_max: int,
    clientes: int,
    precio_venta_por_metro: float,
    semilla: int,
    perdida_corte_mm: int,
) -> list[tuple]:
    """Pedido aleatorio que respeta el catálogo.

    Cada renglón toma un perfil y una aleación mínima que existan en el catálogo
    y una longitud que quepa en alguna barra compatible. El precio de venta es
    proporcional a la longitud.
    """
    errores = []
    if lineas < 1:
        errores.append("Debe pedirse al menos un renglón.")
    if longitud_min < 1 or longitud_min > longitud_max:
        errores.append("El rango de longitudes no es válido.")
    if cantidad_min < 1 or cantidad_min > cantidad_max:
        errores.append("El rango de cantidades no es válido.")
    if clientes < 1:
        errores.append("Debe haber al menos un cliente.")
    niveles = {_texto(a): _entero(n) for a, n in materiales if _texto(a) and _entero(n)}
    compras = [
        (_texto(perfil), niveles[_texto(alea)], _entero(largo))
        for _, perfil, alea, largo, _ in catalogo
        if _texto(perfil) and _texto(alea) in niveles and _entero(largo)
    ]
    if not compras:
        errores.append("El catálogo no tiene barras válidas para generar un pedido.")
    if errores:
        raise ErrorDeValidacion(errores)

    # Combinaciones (perfil, aleación mínima) con sus longitudes posibles dentro del rango.
    opciones = []
    for perfil in sorted({c[0] for c in compras}):
        for alea, nivel in sorted(niveles.items(), key=lambda x: (x[1], x[0])):
            barras = [largo for perf, niv, largo in compras if perf == perfil and niv >= nivel]
            largos = [
                largo for largo in range(longitud_min, longitud_max + 1)
                if any(cabe(largo, barra, perdida_corte_mm) for barra in barras)
            ]
            if largos:
                opciones.append((perfil, alea, largos))
    total_posible = sum(len(o[2]) for o in opciones)
    if total_posible < lineas:
        raise ErrorDeValidacion([
            f"Con ese rango de longitudes solo caben {total_posible} medidas distintas en el catálogo "
            f"y se pidieron {lineas} renglones. Ajusta la configuración."
        ])

    rng = random.Random(semilla)
    usados, pedido = set(), []
    while len(pedido) < lineas:
        perfil, alea, largos = rng.choice(opciones)
        largo = rng.choice(largos)
        if (perfil, alea, largo) in usados:
            continue
        usados.add((perfil, alea, largo))
        venta = round(largo / 1000 * precio_venta_por_metro, 2)
        pedido.append((f"Cliente {rng.randint(1, clientes)}", perfil, largo,
                       rng.randint(cantidad_min, cantidad_max), alea, venta))
    return pedido


def generar_pedido_por_total(
    piezas_totales: int,
    medidas_distintas: int,
    longitud_min: int,
    longitud_max: int,
    semilla: int,
    longitudes_barras: list[int],
    perdida_corte_mm: int,
) -> list[tuple[int, int]]:
    """Pedido de un perfil con un total exacto de piezas: una por medida y el resto al azar.

    Se usa en los escenarios de escalamiento del protocolo de evaluación.
    """
    factibles = [
        largo for largo in range(longitud_min, longitud_max + 1)
        if any(cabe(largo, barra, perdida_corte_mm) for barra in longitudes_barras)
    ]
    if len(factibles) < medidas_distintas or piezas_totales < medidas_distintas:
        raise ErrorDeValidacion(["No se puede generar el pedido con esa configuración."])
    rng = random.Random(semilla)
    medidas = rng.sample(factibles, medidas_distintas)
    cantidades = [1] * medidas_distintas
    for _ in range(piezas_totales - medidas_distintas):
        cantidades[rng.randrange(medidas_distintas)] += 1
    return list(zip(medidas, cantidades))
