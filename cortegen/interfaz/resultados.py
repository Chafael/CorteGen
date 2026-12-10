"""Resultados, cotización y descargas de una ejecución ya realizada."""

from dataclasses import asdict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as componentes

from cortegen.planificacion.recomendacion import seleccionar_alternativas
from cortegen.planificacion.salidas import (
    cotizacion,
    csv_filas,
    exportar_excel,
    exportar_json,
    hoja_corte,
    tabla_barras,
    tabla_eventos,
)

from .graficas import figura_plan, html_plan_3d


def mostrar_resultados(resultado, tarifa_centavos_h):
    escenario = resultado.escenario
    alternativas = seleccionar_alternativas(resultado)
    st.header("Resultados de la última ejecución")
    st.caption(
        f"{len(escenario.piezas)} piezas · {len({p.pedido_id for p in escenario.piezas})} pedidos · "
        f"{resultado.evaluaciones:,} evaluaciones · {resultado.tiempo_computo_s:.2f} s de cómputo"
    )
    if resultado.motivo_parada.startswith("cancelado"):
        st.warning(
            "Búsqueda cancelada. Estos planes atienden todo el lote; la exploración terminó antes de agotar su presupuesto."
        )
    st.caption(
        f"Generaciones completadas: {len(resultado.historial) - 1} de {resultado.config.generaciones}. Motivo: {resultado.motivo_parada}."
    )
    if len(alternativas) < 3:
        st.info(
            f"Se encontraron {len(alternativas)} planes físicos distintos en el archivo no dominado; se muestran los disponibles."
        )
    etiqueta = st.selectbox(
        "Plan a revisar", [a.etiqueta for a in alternativas], key="plan_seleccionado"
    )
    alternativa = next(a for a in alternativas if a.etiqueta == etiqueta)
    ind = alternativa.individuo
    plan = ind.plan
    resumen, cortes, vista_3d, tiempos, economia, evolucion = st.tabs(
        [
            "Resumen y alternativas",
            "Plan de corte",
            "Visualización 3D",
            "Operaciones y tiempos",
            "Cotización",
            "Evolución del AG",
        ]
    )
    with resumen:
        st.dataframe(
            pd.DataFrame(
                [
                    dict(
                        opcion=a.etiqueta,
                        individuo=a.individuo.id,
                        compra_MXN=a.individuo.evaluacion.costo_centavos / 100,
                        tiempo_s=a.individuo.evaluacion.tiempo_ms / 1000,
                        fragmentacion=a.individuo.evaluacion.fragmentacion,
                        A=float(a.aptitud),
                    )
                    for a in alternativas
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Compra adicional", f"${ind.evaluacion.costo_centavos / 100:,.2f}")
        c2.metric("Tiempo operativo", f"{ind.evaluacion.tiempo_ms / 1000:,.3f} s")
        c3.metric("Fragmentación", ind.evaluacion.fragmentacion)
        c4.metric("Aptitud A", f"{alternativa.aptitud:.12f}")
        if alternativa.objetivos_equivalentes:
            st.caption(
                "Esta alternativa tiene decisiones físicas distintas y empata en C/T/F con otra mostrada."
            )
    with cortes:
        st.plotly_chart(figura_plan(escenario, plan), width="stretch", key="diagrama_plan")
        st.caption("Colores por pedido. Rojo: pérdida por corte. Gris: remanente final.")
        st.dataframe(pd.DataFrame(hoja_corte(escenario, plan)), hide_index=True, width="stretch")
        st.subheader("Barras y remanentes finales")
        st.dataframe(pd.DataFrame(tabla_barras(escenario, plan)), hide_index=True, width="stretch")
    with vista_3d:
        st.subheader("Visualización 3D del plan seleccionado")
        if st.checkbox("Mostrar vista 3D", key="vista_3d"):
            st.caption(
                "La animación agrupa piezas por barra; la hoja de corte indica el orden real de trabajo. La animación no representa las duraciones de los eventos."
            )
            componentes.html(html_plan_3d(escenario, plan, etiqueta), height=640, scrolling=False)
    with tiempos:
        eventos = tabla_eventos(escenario, plan)
        st.dataframe(pd.DataFrame(eventos), hide_index=True, width="stretch")
        totales = pd.DataFrame(eventos).groupby("evento", sort=False)["duracion_s"].sum()
        fig = go.Figure(
            go.Bar(x=totales.values, y=totales.index, orientation="h", marker_color="#007E83")
        )
        fig.update_layout(xaxis_title="Segundos", height=330, template="plotly_white")
        st.plotly_chart(fig, width="stretch", key="tiempo_eventos")
        st.caption(
            "Un operario, operaciones secuenciales. Las duraciones son supuestos del escenario; el tiempo de cómputo no se suma aquí."
        )
    with economia:
        cuenta = cotizacion(escenario, plan, tarifa_centavos_h)
        filas = []
        for fila in cuenta["pedidos"]:
            filas.append(
                {
                    k.replace("_centavos", "_MXN"): v / 100 if k.endswith("_centavos") else v
                    for k, v in fila.items()
                }
            )
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
        st.metric("Resultado económico simplificado", f"${cuenta['resultado_centavos'] / 100:,.2f}")
        st.caption(
            "Ingreso fijo menos compras y cargo operativo. El inventario tiene valor previo que no se contabiliza aquí; no es utilidad contable completa. El reparto por pedido conserva los centavos del lote."
        )
    with evolucion:
        historial = pd.DataFrame(resultado.historial)
        for objetivo, escala, unidad in [("C", 100, "MXN"), ("T", 1000, "s"), ("F", 1, "puntos")]:
            fig = go.Figure()
            fig.add_scatter(
                x=historial.generacion,
                y=historial[f"{objetivo}_min"] / escala,
                name="Mínimo de población",
            )
            fig.add_scatter(
                x=historial.generacion,
                y=historial[f"{objetivo}_promedio"] / escala,
                name="Promedio de población",
            )
            fig.update_layout(
                title=f"{objetivo} ({unidad})",
                xaxis_title="Generación",
                height=260,
                template="plotly_white",
            )
            st.plotly_chart(fig, width="stretch", key=f"evolucion_{objetivo}")
        st.caption(
            "Los mínimos de C/T/F pueden pertenecer a individuos diferentes; no son un único plan."
        )
        st.line_chart(
            historial.set_index("generacion")[
                ["planes_archivados", "vectores_archivados", "firmas_poblacion"]
            ]
        )
        fig_aptitud = go.Figure()
        for columna, etiqueta in (
            ("A_mejor_pre_poda", "Mejor"),
            ("A_promedio_pre_poda", "Promedio"),
            ("A_peor_pre_poda", "Peor"),
        ):
            fig_aptitud.add_scatter(
                x=historial.generacion,
                y=historial[columna],
                mode="lines+markers",
                name=etiqueta,
            )
        fig_aptitud.update_layout(
            title="Evolución de la aptitud A antes de la poda",
            xaxis_title="Generación",
            yaxis_title="Aptitud A (mayor es mejor)",
            template="plotly_white",
        )
        st.plotly_chart(fig_aptitud, width="stretch", key="evolucion_aptitud_pre_poda")
        st.caption(
            "Cada punto resume padres e hijos ya mutados antes de la poda; en la generación 0 solo existe la población inicial. La mayor A del archivo también queda en el historial exportado. NSGA-II sigue seleccionando por rango y diversidad."
        )
        with st.expander("Parámetros y referencias de la ejecución"):
            st.json(
                dict(
                    config=asdict(resultado.config),
                    referencias=asdict(resultado.referencias),
                    evaluaciones=resultado.evaluaciones,
                    genes_mutados=resultado.genes_mutados,
                    p_mutacion=resultado.p_mutacion_usada,
                    planes_archivados=len(resultado.archivo),
                    motivo_parada=resultado.motivo_parada,
                )
            )
    st.subheader("Descargar resultados")
    d1, d2, d3 = st.columns(3)
    d1.download_button(
        "Ejecución completa (JSON)",
        exportar_json(resultado),
        "cortegen_ejecucion.json",
        "application/json",
    )
    d2.download_button(
        "Hoja de corte (CSV)",
        csv_filas(hoja_corte(escenario, plan)),
        "cortegen_cortes.csv",
        "text/csv",
    )
    d3.download_button(
        "Reporte de alternativas (Excel)",
        exportar_excel(resultado, tarifa_centavos_h),
        "cortegen_resultados.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
