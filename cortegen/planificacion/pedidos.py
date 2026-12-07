"""Adaptación de líneas de pedido a piezas físicas, sin dependencia de pandas."""

import random
from collections import OrderedDict
from dataclasses import replace

from .dominio import Escenario, Pieza
from .reglas import validar_escenario
from .unidades import decimal_finito, longitud_cmm


def expandir_lineas(filas) -> tuple[Pieza, ...]:
    piezas = []
    for numero, fila in enumerate(filas, 1):
        try:
            pedido, cliente, perfil = (fila[c] for c in ("pedido", "cliente", "perfil"))
            cantidad = decimal_finito(fila["cantidad"], "cantidad")
            if cantidad < 1 or cantidad != cantidad.to_integral_value():
                raise ValueError("La cantidad debe ser un entero positivo.")
            largo = longitud_cmm(fila["longitud_mm"])
            precio = decimal_finito(fila["precio_venta_mxn"], "precio de venta") * 100
            if precio < 0 or precio != precio.to_integral_value():
                raise ValueError("Precio no negativo, con máximo dos decimales.")
            for unidad in range(1, int(cantidad) + 1):
                piezas.append(
                    Pieza(
                        f"L{numero:03d}-P{unidad:04d}",
                        pedido,
                        cliente,
                        perfil,
                        largo,
                        int(precio),
                        fila["material"],
                    )
                )
        except (ValueError, KeyError) as exc:
            raise ValueError(f"Línea {numero}: {exc}") from exc
    if not piezas:
        raise ValueError("Agrega al menos una línea de pedido.")
    return tuple(piezas)


def construir_lote(base: Escenario, filas) -> Escenario:
    escenario = replace(base, piezas=expandir_lineas(filas))
    validar_escenario(escenario)
    return escenario


def lineas_del_escenario(escenario: Escenario) -> list[dict]:
    grupos = OrderedDict()
    for p in escenario.piezas:
        clave = (
            p.pedido_id,
            p.cliente_id,
            p.perfil_id,
            p.longitud_cmm,
            p.precio_venta_centavos,
            p.material_id,
        )
        grupos[clave] = grupos.get(clave, 0) + 1
    return [
        dict(
            pedido=o,
            cliente=c,
            perfil=f,
            material=m,
            longitud_mm=longitud / 100,
            cantidad=q,
            precio_venta_mxn=v / 100,
        )
        for (o, c, f, longitud, v, m), q in grupos.items()
    ]


def generar_pedidos(base: Escenario, cantidad: int, semilla: int) -> list[dict]:
    """Generador de entradas independiente del RNG del algoritmo genético."""
    if type(cantidad) is not int or not 1 <= cantidad <= 20:
        raise ValueError("Genera entre 1 y 20 pedidos por lote.")
    rng = random.Random(semilla)
    filas = []
    for numero in range(1, cantidad + 1):
        for _ in range(2):
            # Elegir entre piezas ya validadas mantiene la cobertura del escenario.
            patron = rng.choice(base.piezas)
            filas.append(
                dict(
                    pedido=f"PED-{numero:02d}",
                    cliente=f"Cliente {numero}",
                    perfil=patron.perfil_id,
                    material=patron.material_id,
                    longitud_mm=patron.longitud_cmm / 100,
                    cantidad=rng.randint(1, 3),
                    precio_venta_mxn=patron.precio_venta_centavos / 100,
                )
            )
    return filas
