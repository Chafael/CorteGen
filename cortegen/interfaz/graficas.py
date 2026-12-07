"""Figuras derivadas del plan real, con kerf por operación y unidades legibles."""

import html

import plotly.graph_objects as go

from cortegen.planificacion.dominio import BarraInventario
from cortegen.planificacion.salidas import hoja_corte
from cortegen.plantilla_3d import html_taller3d

COLORES = ("#007E83", "#E69F00", "#5B5BD6", "#CC6677", "#4477AA", "#228833", "#AA3377", "#66CCEE")


def figura_plan(escenario, plan):
    pedidos = sorted({p.pedido_id for p in escenario.piezas})
    colores = {o: COLORES[k % len(COLORES)] for k, o in enumerate(pedidos)}
    barras = {b.id: b for b in plan.barras}
    figura = go.Figure()
    leyenda = set()
    for fila in hoja_corte(escenario, plan):
        barra = barras[fila["barra"]]
        inicio = barra.longitud_inicial_cmm / 100 - fila["tramo_antes_mm"]
        nombre = f"Barra {barra.id} · {barra.fuente_id}"
        pedido = fila["pedido"]
        figura.add_trace(
            go.Bar(
                y=[nombre],
                x=[fila["longitud_mm"]],
                base=[inicio],
                orientation="h",
                name=pedido,
                legendgroup=pedido,
                showlegend=pedido not in leyenda,
                marker_color=colores[pedido],
                text=[f"{fila['longitud_mm']:g} mm"],
                hovertext=[
                    html.escape(
                        f"Paso {fila['paso']} · {fila['pieza']} · {pedido} · {fila['configuracion']}"
                    )
                ],
                hovertemplate="%{hovertext}<extra></extra>",
            )
        )
        leyenda.add(pedido)
        if fila["kerf_mm"]:
            figura.add_trace(
                go.Bar(
                    y=[nombre],
                    x=[fila["kerf_mm"]],
                    base=[inicio + fila["longitud_mm"]],
                    orientation="h",
                    marker_color="#C64040",
                    showlegend=False,
                    name="Kerf",
                    hovertemplate="Pérdida: %{x} mm<extra></extra>",
                )
            )
    for b in plan.barras:
        if b.restante_cmm:
            figura.add_trace(
                go.Bar(
                    y=[f"Barra {b.id} · {b.fuente_id}"],
                    x=[b.restante_cmm / 100],
                    base=[(b.longitud_inicial_cmm - b.restante_cmm) / 100],
                    orientation="h",
                    marker_color="#CBD5E1",
                    showlegend=False,
                    name="Remanente",
                    hovertemplate="Remanente: %{x} mm<extra></extra>",
                )
            )
    figura.update_layout(
        barmode="overlay",
        height=max(250, 90 * len(plan.barras)),
        xaxis_title="Longitud (mm)",
        yaxis_title="",
        margin=dict(l=0, r=20, t=20, b=40),
        legend_title="Pedido",
        template="plotly_white",
    )
    figura.update_yaxes(autorange="reversed")
    return figura


def html_plan_3d(escenario, plan, titulo):
    fuentes = {f.id: f for f in escenario.inventario + escenario.ofertas}
    filas = hoja_corte(escenario, plan)
    medidas = sorted({f["longitud_mm"] for f in filas}, reverse=True)
    colores = {medida: COLORES[i % len(COLORES)] for i, medida in enumerate(medidas)}
    barras = []
    for b in plan.barras:
        piezas = []
        for f in filas:
            if f["barra"] == b.id:
                piezas.append(
                    dict(
                        id=f["pieza"],
                        cliente=f["cliente"],
                        color=colores[f["longitud_mm"]],
                        longitud=f["longitud_mm"],
                        inicio=b.longitud_inicial_cmm / 100 - f["tramo_antes_mm"],
                        corte=f["configuracion"] != "Sin corte",
                        perdida=f["kerf_mm"],
                    )
                )
        barras.append(
            dict(
                etiqueta=f"Barra {b.id}",
                fuente=html.escape(b.fuente_id),
                inventario=isinstance(fuentes[b.fuente_id], BarraInventario),
                aleacion=html.escape(fuentes[b.fuente_id].material_id),
                perfil=html.escape(fuentes[b.fuente_id].perfil_id),
                longitud=b.longitud_inicial_cmm / 100,
                piezas=piezas,
                sobrante=b.restante_cmm / 100,
                inicio_sobrante=(b.longitud_inicial_cmm - b.restante_cmm) / 100,
            )
        )
    datos = dict(
        titulo=titulo,
        modelo_rectificado=True,
        perdida=0,
        barras=barras,
        medidas=[dict(medida=medida, color=colores[medida]) for medida in medidas],
    )
    # Impide cerrar el bloque script con texto de un archivo importado.
    return html_taller3d(datos)
