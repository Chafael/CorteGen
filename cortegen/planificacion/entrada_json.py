"""Adaptador JSON. Convierte unidades y rechaza campos que alteren el contrato."""

import json
from dataclasses import fields
from decimal import Decimal
from pathlib import Path

from .constructor import filas_desde_vector
from .dominio import (
    BarraInventario,
    Configuracion,
    Escenario,
    Maquina,
    OfertaCompra,
    Parametros,
    Perfil,
    Pieza,
)
from .reglas import validar_escenario
from .unidades import longitud_cmm


def _rechazar_constante(valor):
    raise ValueError(f"JSON contiene un número no finito: {valor}.")


def documento_desde_json(texto: str | bytes) -> dict:
    datos = json.loads(
        texto,
        parse_float=Decimal,
        parse_constant=_rechazar_constante,
    )
    if not isinstance(datos, dict):
        raise ValueError("El documento debe ser un objeto JSON.")
    return datos


def leer_documento(ruta: str | Path) -> dict:
    return documento_desde_json(Path(ruta).read_text(encoding="utf-8"))


def _campos(datos, obligatorios, opcionales=()):
    if not isinstance(datos, dict):
        raise ValueError("Se esperaba un objeto JSON.")
    faltan = set(obligatorios) - datos.keys()
    sobran = datos.keys() - set(obligatorios) - set(opcionales)
    if faltan or sobran:
        raise ValueError(f"Campos faltantes: {sorted(faltan)}; no admitidos: {sorted(sobran)}.")


def _conjunto(datos, nombre):
    if not isinstance(datos, list) or any(not isinstance(v, str) for v in datos):
        raise ValueError(f"{nombre}: se esperaba una lista de IDs.")
    if len(set(datos)) != len(datos):
        raise ValueError(f"{nombre}: IDs repetidos.")
    return frozenset(datos)


def _entidad(tipo, fila):
    traduccion = {
        "longitud_mm": "longitud_cmm",
        "kerf_mm": "kerf_cmm",
        "entrada_minima_mm": "entrada_minima_cmm",
        "pieza_minima_mm": "pieza_minima_cmm",
    }
    claves = {f.name for f in fields(tipo)}
    externos = {
        next((k for k, v in traduccion.items() if v == nombre), nombre) for nombre in claves
    }
    _campos(fila, (), externos)
    valores = {}
    for clave, valor in fila.items():
        if clave in traduccion:
            valores[traduccion[clave]] = longitud_cmm(valor)
        elif clave in ("perfiles_compatibles", "accesorios_requeridos"):
            valores[clave] = _conjunto(valor, clave)
        else:
            valores[clave] = valor
    try:
        return tipo(**valores)
    except TypeError as exc:
        raise ValueError(f"Campos incompletos o tipos incorrectos en {tipo.__name__}.") from exc


def escenario_desde_dict(datos: dict) -> Escenario:
    tipos = {
        "perfiles": Perfil,
        "piezas": Pieza,
        "inventario": BarraInventario,
        "ofertas": OfertaCompra,
        "maquinas": Maquina,
        "configuraciones": Configuracion,
    }
    _campos(
        datos,
        ("schema_version", *tipos),
        ("descripcion", "procedencia", "accesorios", "parametros", "claves", "esperado"),
    )
    if datos["schema_version"] != "1.0":
        raise ValueError("schema_version debe ser '1.0' para planificación.")
    colecciones = {}
    for nombre, tipo in tipos.items():
        if not isinstance(datos[nombre], list):
            raise ValueError(f"{nombre}: se esperaba una lista.")
        colecciones[nombre] = tuple(_entidad(tipo, fila) for fila in datos[nombre])
    parametros = datos.get("parametros", {})
    _campos(
        parametros,
        (),
        {f.name for f in fields(Parametros)} - {"umbral_remanente_cmm"} | {"umbral_remanente_mm"},
    )
    parametros = dict(parametros)
    if "umbral_remanente_mm" in parametros:
        parametros["umbral_remanente_cmm"] = longitud_cmm(parametros.pop("umbral_remanente_mm"))
    escenario = Escenario(
        **colecciones,
        parametros=Parametros(**parametros),
        accesorios=_conjunto(datos.get("accesorios", []), "accesorios"),
    )
    validar_escenario(escenario)
    return escenario


def cargar_escenario(ruta: str | Path) -> Escenario:
    return escenario_desde_dict(leer_documento(ruta))


def configuracion_ag_desde_dict(datos: dict):
    """Los decimales de JSON se convierten solo para las probabilidades del AG."""
    from .evolucion import ConfigAG

    _campos(datos, (), {f.name for f in fields(ConfigAG)})
    valores = dict(datos)
    for campo in ("p_cruce", "p_mutacion"):
        if isinstance(valores.get(campo), Decimal):
            valores[campo] = float(valores[campo])
    return ConfigAG(**valores)


def claves_desde_dict(datos: dict, n: int) -> tuple[tuple[float, ...], ...]:
    filas = datos.get("claves")
    if (
        not isinstance(filas, list)
        or len(filas) != n
        or any(not isinstance(f, list) or len(f) != 4 for f in filas)
    ):
        raise ValueError("El JSON debe incluir n filas de cuatro claves p/a/s/h.")
    vector = [float(v) if isinstance(v, Decimal) else v for fila in filas for v in fila]
    return filas_desde_vector(vector, n)
