"""Orquestación de la pantalla; la búsqueda, reglas y salidas son casos de uso."""

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from cortegen.planificacion.entrada_json import (
    cargar_escenario,
    documento_desde_json,
    escenario_desde_dict,
)
from cortegen.planificacion.evolucion import ConfigAG, ejecutar_ag
from cortegen.planificacion.pedidos import (
    construir_lote,
    generar_pedidos,
    lineas_del_escenario,
)
from cortegen.planificacion.unidades import milisegundos

from .resultados import mostrar_resultados

DATOS = Path(__file__).resolve().parents[2] / "datos" / "planificacion"
ESCENARIOS = {
    "Catálogo base": "catalogo_base.json",
    "Ejemplo de estudio": "ejemplo_estudio.json",
    "Ejemplo guía técnica": "ejemplo_guia_v3.json",
}


def _pesos():
    st.subheader("Preferencias para recomendar")
    st.caption(
        "Estos pesos eligen la recomendación al terminar; no cambian la selección de NSGA-II. Puedes cambiarlos después sin repetir la búsqueda."
    )
    columnas = st.columns(3)
    pesos = tuple(
        Decimal(
            str(
                col.number_input(
                    etiqueta, min_value=0, max_value=100, value=valor, step=5, key=clave
                )
            )
        )
        / 100
        for col, etiqueta, valor, clave in zip(
            columnas,
            ["Costo (%)", "Tiempo (%)", "Fragmentación (%)"],
            [50, 30, 20],
            ["peso_C", "peso_T", "peso_F"],
        )
    )
    if sum(pesos) != 1:
        st.error("Los porcentajes de recomendación deben sumar 100.")
        return None
    return pesos


def _configuracion():
    with st.expander("Parámetros del algoritmo"):
        c1, c2, c3 = st.columns(3)
        p = c1.number_input(
            "Población", min_value=2, max_value=500, value=100, step=1, key="poblacion"
        )
        g = c2.number_input(
            "Generaciones", min_value=0, max_value=2000, value=200, step=1, key="generaciones"
        )
        seed = c3.number_input("Semilla del AG", min_value=0, value=42, step=1, key="semilla_ag")
        cruce = st.number_input(
            "Probabilidad de cruza",
            min_value=0.0,
            max_value=1.0,
            value=0.9,
            step=0.05,
            key="p_cruce",
        )
        automatica = st.checkbox(
            "Mutación automática: 1/(4 × piezas)", value=True, key="mutacion_automatica"
        )
        pm = (
            None
            if automatica
            else st.number_input(
                "Probabilidad de mutación por gen",
                min_value=0.0,
                max_value=1.0,
                value=0.05,
                step=0.01,
                key="p_mutacion",
            )
        )
        st.caption(
            f"Presupuesto: {p * (g + 1):,} evaluaciones. La generación inicial es la 0. El paro base depende del presupuesto, no del estancamiento de J."
        )
    return ConfigAG(int(p), int(g), float(cruce), pm, int(seed))


def _recursos(base, identidad):
    with st.expander("Inventario, compras y herramientas"):
        st.subheader("Perfiles del escenario")
        st.dataframe(
            pd.DataFrame(
                [
                    dict(
                        perfil=p.id,
                        altura_mm=float(p.altura_mm),
                        pared_mm=float(p.pared_mm),
                        accesorios=", ".join(sorted(p.accesorios_requeridos)),
                    )
                    for p in base.perfiles
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        st.subheader("Inventario inicial: barras completas")
        st.dataframe(
            pd.DataFrame(
                [
                    dict(id=b.id, perfil=b.perfil_id, longitud_mm=b.longitud_cmm / 100)
                    for b in base.inventario
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        st.subheader("Catálogo de compras: disponibilidad ilimitada")
        st.dataframe(
            pd.DataFrame(
                [
                    dict(
                        id=f.id,
                        perfil=f.perfil_id,
                        longitud_mm=f.longitud_cmm / 100,
                        precio_MXN=f.precio_centavos / 100,
                    )
                    for f in base.ofertas
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "Cada evaluación reinicia el inventario. Los remanentes aparecen durante el plan; no se consumen recursos reales al comparar individuos."
        )
        activas = st.multiselect(
            "Configuraciones disponibles",
            [c.id for c in base.configuraciones],
            default=[c.id for c in base.configuraciones if c.habilitada],
            key=f"herramientas_{identidad}",
        )
        st.dataframe(
            pd.DataFrame(
                [
                    dict(
                        configuracion=c.id,
                        maquina=c.maquina_id,
                        disco=c.disco_id,
                        kerf_mm=c.kerf_cmm / 100,
                        avance_simulado_mm_min=float(c.avance_mm_min),
                        entrada_minima_mm=c.entrada_minima_cmm / 100,
                        pieza_minima_mm=c.pieza_minima_cmm / 100,
                    )
                    for c in base.configuraciones
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        matriz = pd.DataFrame(
            {
                c.id: [int(p.id in c.perfiles_compatibles) for p in base.perfiles]
                for c in base.configuraciones
            },
            index=[p.id for p in base.perfiles],
        )
        st.subheader("Compatibilidad perfil / configuración")
        st.dataframe(matriz, width="stretch")
        st.caption(
            "La matriz es parte del escenario aprobado; además se aplican mínimos, habilitación de máquinas y accesorios disponibles. Precios y tiempos son supuestos académicos."
        )
        st.subheader("Tiempos de operación")
        cambios = {}
        for campo, etiqueta in [
            ("carga_ms", "Carga de barra (s)"),
            ("recarga_ms", "Recarga de tramo (s)"),
            ("ajuste_ms", "Ajuste de medida (s)"),
            ("sujecion_ms", "Sujeción y liberación (s)"),
            ("traslado_ms", "Traslado entre estaciones (s)"),
            ("cambio_disco_ms", "Cambio de disco (s)"),
        ]:
            valor = st.number_input(
                etiqueta,
                min_value=0.001 if campo == "carga_ms" else 0.0,
                value=getattr(base.parametros, campo) / 1000,
                step=1.0,
                format="%.3f",
                key=f"{campo}_{identidad}",
            )
            cambios[campo] = milisegundos(Decimal(str(valor)))
        st.caption(
            "Tiempo de corte simulado: aproximación + 60 × altura / avance × pared / pared de referencia. El estado de cada estación determina los demás eventos."
        )
    return replace(
        base,
        configuraciones=tuple(replace(c, habilitada=c.id in activas) for c in base.configuraciones),
        parametros=replace(base.parametros, **cambios),
    )


def mostrar_aplicacion():
    st.set_page_config(page_title="CorteGen", layout="wide")
    st.title("CorteGen")
    st.write(
        "Planifica varios pedidos juntos, compara formas de cortar y revisa las compras, herramientas y remanentes."
    )
    eleccion = st.selectbox("Escenario de partida", list(ESCENARIOS), key="escenario")
    archivo = st.file_uploader(
        "Importar escenario o ejecución (JSON)", type=["json"], key="archivo_escenario"
    )
    st.caption(
        "Al importar una ejecución se recuperan sus pedidos y recursos. Los parámetros del AG se configuran abajo; la exportación JSON los conserva para reproducirla también por consola."
    )
    try:
        if archivo is not None:
            contenido = archivo.getvalue()
            documento = documento_desde_json(contenido)
            base = escenario_desde_dict(documento.get("escenario", documento))
            identidad = "archivo-" + sha256(contenido).hexdigest()
        else:
            base = cargar_escenario(DATOS / ESCENARIOS[eleccion])
            identidad = ESCENARIOS[eleccion]
    except (ValueError, OSError) as exc:
        st.error(f"No se pudo cargar el escenario: {exc}")
        return
    if st.session_state.get("fuente_actual") != identidad:
        st.session_state.fuente_actual = identidad
        st.session_state.lineas = lineas_del_escenario(base)
        st.session_state.revision_editor = st.session_state.get("revision_editor", 0) + 1
        st.session_state.ejecucion = None
    st.subheader("Pedidos del lote")
    st.caption(
        "Cada fila es una medida solicitada. Usa el mismo pedido y cliente en sus líneas; distintos pedidos pueden compartir una barra."
    )
    with st.expander("Generar varios pedidos de ejemplo"):
        n = st.number_input(
            "Número de pedidos", min_value=1, max_value=20, value=2, key="numero_pedidos"
        )
        seed = st.number_input(
            "Semilla para generar pedidos", min_value=0, value=42, key="semilla_pedidos"
        )
        if st.button("Generar pedidos", key="generar_pedidos"):
            st.session_state.lineas = generar_pedidos(base, int(n), int(seed))
            st.session_state.revision_editor += 1
            st.session_state.ejecucion = None
            st.rerun()
    frame = st.data_editor(
        pd.DataFrame(
            st.session_state.lineas,
            columns=["pedido", "cliente", "perfil", "longitud_mm", "cantidad", "precio_venta_mxn"],
        ),
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key=f"lineas_{st.session_state.revision_editor}",
        column_config={
            "pedido": st.column_config.TextColumn("Pedido", required=True),
            "cliente": st.column_config.TextColumn("Cliente", required=True),
            "perfil": st.column_config.SelectboxColumn(
                "Perfil", options=[p.id for p in base.perfiles], required=True
            ),
            "longitud_mm": st.column_config.NumberColumn(
                "Longitud (mm)", min_value=0.01, step=0.01, required=True
            ),
            "cantidad": st.column_config.NumberColumn(
                "Cantidad", min_value=1, step=1, required=True
            ),
            "precio_venta_mxn": st.column_config.NumberColumn(
                "Precio unitario (MXN)", min_value=0.0, step=0.01, required=True
            ),
        },
    )
    filas = frame.dropna(how="all").to_dict("records")
    base = _recursos(base, identidad)
    config = _configuracion()
    pesos = _pesos()
    tarifa = st.number_input(
        "Tarifa operativa (MXN/h)", min_value=0.0, value=300.0, step=10.0, key="tarifa"
    )
    firma = sha256(repr((base, filas)).encode()).hexdigest()
    if st.button("Optimizar lote", type="primary", key="optimizar", disabled=pesos is None):
        try:
            escenario = base if filas == lineas_del_escenario(base) else construir_lote(base, filas)
            avance = st.progress(0, text="Preparando población inicial…")

            def progreso(g, total):
                avance.progress(g / total if total else 1.0, text=f"Generación {g} de {total}")

            with st.spinner("Buscando planes con NSGA-II…"):
                resultado = ejecutar_ag(
                    escenario, config, al_avanzar=progreso, pesos_historial=pesos
                )
            st.session_state.ejecucion = resultado
            st.session_state.firma_ejecucion = firma
            st.session_state.pop("plan_seleccionado", None)
            st.success("Búsqueda terminada. Todos los planes mostrados atienden el lote completo.")
        except ValueError as exc:
            st.error(str(exc))
    resultado = st.session_state.get("ejecucion")
    if resultado is not None and pesos is not None:
        if st.session_state.firma_ejecucion != firma:
            st.warning(
                "Los pedidos o recursos cambiaron. Optimiza el lote para obtener resultados de estas entradas."
            )
        else:
            mostrar_resultados(resultado, pesos, int(Decimal(str(tarifa)) * 100))
    with st.expander("Cómo funciona la búsqueda"):
        st.markdown(
            "**p** decide el orden; **a** reutiliza una barra abierta o abre otra; **s** selecciona la fuente completa; **h** elige una configuración compatible. "
            "Los hijos se generan por cruza uniforme y mutación. NSGA-II compara C/T/F mediante rango y distancia de diversidad; J recomienda después. "
            "Se conservan los planes no dominados encontrados, sin garantizar el óptimo global ni inventar tres alternativas cuando no existen."
        )
