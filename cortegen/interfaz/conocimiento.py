"""Catálogos de consulta, matrices con fundamento y fuentes de cada ficha."""

from dataclasses import asdict

import pandas as pd
import streamlit as st

from cortegen.planificacion.compatibilidad import material_compatible


def _tabla(filas):
    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")


def _ficha(entidad):
    return {
        k: ", ".join(sorted(v))
        if isinstance(v, frozenset)
        else float(v)
        if hasattr(v, "as_tuple")
        else v
        for k, v in asdict(entidad).items()
    }


def mostrar_conocimiento(base):
    st.header("Base de conocimiento")
    st.caption(
        "Consulta independiente. Precios, avances y tiempos auxiliares son supuestos académicos. "
        "Las fichas y sus fuentes explican el escenario; no constituyen una validación industrial."
    )
    materiales, perfiles, compras, herramientas, compatibilidad, tiempos, fuentes = st.tabs(
        [
            "Materiales",
            "Perfiles",
            "Catálogo de compras",
            "Herramientas y máquinas",
            "Compatibilidad",
            "Tiempos de referencia",
            "Fuentes documentales",
        ]
    )
    with materiales:
        _tabla([_ficha(m) for m in base.materiales])
        st.info(
            "Aleación y temple son requisitos. No existe una escala de calidad superior. "
            "Una combinación no autorizada se rechaza; las sustituciones son direccionales y documentadas."
        )
    with perfiles:
        _tabla([_ficha(p) for p in base.perfiles])
        st.caption(
            "Rectangulares: ancho mayor sobre la mesa. Redondos: altura y ancho representan el diámetro. "
            "La pared forma parte de la geometría; el material se especifica por separado en cada pedido y barra."
        )
    with compras:
        st.info("Disponibilidad comercial ilimitada; existencias del taller en Inventario.")
        _tabla(
            [
                dict(
                    id=o.id,
                    perfil=o.perfil_id,
                    material=o.material_id,
                    longitud_mm=o.longitud_cmm / 100,
                    precio_MXN=o.precio_centavos / 100,
                )
                for o in base.ofertas
            ]
        )
    with herramientas:
        st.caption(
            "Accesorios disponibles: " + (", ".join(sorted(base.accesorios)) or "ninguno declarado")
        )
        st.subheader("Máquinas y capacidades")
        _tabla(
            [
                {
                    k.replace("_cmm", "_mm"): v / 100 if k.endswith("_cmm") else v
                    for k, v in _ficha(m).items()
                }
                for m in base.maquinas
            ]
        )
        st.subheader("Discos")
        _tabla(
            [
                {
                    k.replace("_cmm", "_mm"): v / 100 if k.endswith("_cmm") else v
                    for k, v in _ficha(d).items()
                }
                for d in base.discos
            ]
        )
        st.subheader("Configuraciones máquina–disco")
        _tabla(
            [
                {
                    k.replace("_cmm", "_mm"): v / 100 if k.endswith("_cmm") else v
                    for k, v in _ficha(c).items()
                }
                for c in base.configuraciones
            ]
        )
        st.caption(
            "Avance equivalente: simulación. RPM: ficha documental; no determina por sí sola el tiempo de corte."
        )
    with compatibilidad:
        m_material, m_montaje, m_perfil, m_corte = st.tabs(
            [
                "Material solicitado / disponible",
                "Máquina / disco",
                "Perfil / configuración",
                "Material / configuración",
            ]
        )
        with m_material:
            pedidos = sorted({p.pedido_id for p in base.piezas})
            pedido = st.selectbox(
                "Pedido para consultar compatibilidad", pedidos, key="pedido_matriz_material"
            )
            if any(r.tipo == "supuesto_academico" for r in base.compatibilidad_materiales):
                st.info(
                    "Este ejemplo contiene alternativas aceptadas por clientes ficticios para piezas decorativas. Son supuestos académicos, delimitados por pedido; no equivalencias generales de manufactura."
                )
            st.dataframe(
                pd.DataFrame(
                    {
                        d.id: [
                            int(material_compatible(base, r.id, d.id, pedido))
                            for r in base.materiales
                        ]
                        for d in base.materiales
                    },
                    index=[r.id for r in base.materiales],
                ),
                width="stretch",
            )
            st.caption(
                "Filas: material solicitado. Columnas: material disponible. Diagonal: coincidencia exacta. "
                "Los materiales del escenario aparecen en filas y columnas. No se inventan equivalencias entre aleaciones o temples."
            )
            if base.compatibilidad_materiales:
                _tabla(
                    [
                        _ficha(r)
                        for r in base.compatibilidad_materiales
                        if not r.pedidos or pedido in r.pedidos
                    ]
                )
        with m_montaje:
            st.dataframe(
                pd.DataFrame(
                    {
                        d.id: [
                            int(
                                any(
                                    c.maquina_id == m.id and c.disco_id == d.id
                                    for c in base.configuraciones
                                )
                            )
                            for m in base.maquinas
                        ]
                        for d in base.discos
                    },
                    index=[m.id for m in base.maquinas],
                ),
                width="stretch",
            )
            st.caption("Configuraciones declaradas y verificadas por diámetro, eje, RPM y kerf.")
        with m_perfil:
            st.dataframe(
                pd.DataFrame(
                    {
                        c.id: [int(p.id in c.perfiles_compatibles) for p in base.perfiles]
                        for c in base.configuraciones
                    },
                    index=[p.id for p in base.perfiles],
                ),
                width="stretch",
            )
            st.caption(
                "Se contrasta con sección, dimensiones y capacidades de máquina. Durante el corte se verifican "
                "también mínimos, accesorios, material, habilitación y longitud con kerf."
            )
        with m_corte:
            st.dataframe(
                pd.DataFrame(
                    {
                        c.id: [int(m.id in c.materiales_compatibles) for m in base.materiales]
                        for c in base.configuraciones
                    },
                    index=[m.id for m in base.materiales],
                ),
                width="stretch",
            )
    with tiempos:
        etiquetas = {
            "carga_ms": "Carga de barra",
            "recarga_ms": "Recarga de tramo",
            "ajuste_ms": "Ajuste de medida",
            "sujecion_ms": "Sujeción y liberación",
            "traslado_ms": "Traslado entre estaciones",
            "cambio_disco_ms": "Cambio de disco",
            "aproximacion_ms": "Aproximación y retorno",
        }
        _tabla(
            [
                dict(operacion=nombre, segundos=getattr(base.parametros, campo) / 1000)
                for campo, nombre in etiquetas.items()
            ]
        )
        st.write(
            "Corte simulado: aproximación + 60 × altura / avance × pared / pared de referencia."
        )
        st.caption(
            "Ajustes de la corrida en Configuración y ejecución. Las referencias se congelan antes de evolucionar."
        )
    with fuentes:
        st.write(base.procedencia.documento)
        st.write(base.procedencia.perfiles_y_configuraciones)
        st.write(base.procedencia.precios_y_tiempos)
        st.dataframe(
            pd.DataFrame([asdict(f) for f in base.procedencia.fuentes]),
            hide_index=True,
            width="stretch",
            column_config={"url": st.column_config.LinkColumn("Fuente oficial")},
        )
        for supuesto in base.procedencia.supuestos:
            st.write("• " + supuesto)
