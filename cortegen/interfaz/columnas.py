"""Columnas legibles sin alterar los identificadores que recibe el dominio."""

import inspect

import streamlit as st

from cortegen.planificacion.compatibilidad import ficha_perfil


def columna_perfil(base):
    fichas = {p.id: ficha_perfil(p) for p in base.perfiles}
    opciones = dict(
        options=list(fichas),
        required=True,
        help="Geometría del perfil; el material se elige por separado.",
    )
    # Versiones anteriores de Streamlit conservan IDs y la ficha está en Conocimiento.
    if "format_func" in inspect.signature(st.column_config.SelectboxColumn).parameters:
        opciones["format_func"] = lambda valor: fichas.get(valor, valor)
    return st.column_config.SelectboxColumn("Perfil", **opciones)


def columna_material(base):
    return st.column_config.SelectboxColumn(
        "Material (aleación–temple)", options=[m.id for m in base.materiales], required=True
    )
