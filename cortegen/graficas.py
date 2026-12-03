"""Gráficas de la interfaz (Plotly)."""
from __future__ import annotations


import plotly.graph_objects as go

from .plan import Plan
from .resultados import mxn, segundos

AZUL = "#2a78d6"
NARANJA = "#eb6834"
AGUA = "#1baf7a"
AMARILLO = "#eda100"
TINTA = "#0F172A"
TEXTO = "#475569"
REJILLA = "#E2E8F0"
SOBRANTE = "#E2E8F0"


def _base(fig: go.Figure, titulo: str, alto: int) -> go.Figure:
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=17, color=TINTA, family="Fira Sans, sans-serif", weight=600)),
        height=alto,
        margin=dict(l=10, r=10, t=50, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(color=TEXTO, family="Fira Sans, sans-serif", size=14),
        hoverlabel=dict(font=dict(family="Fira Sans, sans-serif"), bgcolor="white", bordercolor=REJILLA),
        legend=dict(orientation="h", yanchor="top", y=-0.25, xanchor="left", x=0),
    )
    fig.update_xaxes(gridcolor=REJILLA, zeroline=False)
    fig.update_yaxes(gridcolor=REJILLA, zeroline=False)
    return fig


# Paleta categórica para clientes, en orden fijo (nunca se recicla).
COLORES_CLIENTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6"]
TEXTO_SOBRE_COLOR = {AMARILLO: TINTA}
OTROS = "#8a897f"


def colores_por_cliente(clientes: list[str]) -> dict[str, str]:
    """Color fijo por cliente según el orden del pedido. Del octavo en adelante van en gris."""
    return {c: COLORES_CLIENTE[i] if i < len(COLORES_CLIENTE) else OTROS for i, c in enumerate(clientes)}


def figura_plan(plan: Plan, perdida_corte_mm: int, clientes: list[str],
                longitud_max: int | None = None, compacta: bool = False, por_medida: bool = False) -> go.Figure:
    """Barras segmentadas: piezas, pérdida por corte y sobrante de cada barra.

    El color de cada pieza es su cliente o, con `por_medida`, su medida (útil cuando el pedido es de un solo
    cliente). `longitud_max` fija el eje para comparar varios planes con la misma escala.
    `compacta` pone la leyenda abajo, para gráficas angostas en columnas.
    """
    if por_medida:
        grupos = [f"{m} mm" for m in sorted({p.longitud_mm for b in plan.barras for p in b.piezas}, reverse=True)]
        grupo_de = lambda pieza: f"{pieza.longitud_mm} mm"  # noqa: E731
    else:
        grupos = list(clientes)
        grupo_de = lambda pieza: pieza.cliente  # noqa: E731
    colores = colores_por_cliente(grupos)
    nombres = {g: (g if colores[g] != OTROS else "Otras") for g in grupos}
    # Un grupo por cliente (o medida) en orden, para que la leyenda siga ese orden.
    piezas: dict[str, dict] = {
        nombres[g]: dict(x=[], base=[], y=[], text=[], hover=[], color=colores[g]) for g in grupos
    }
    cortes = dict(x=[], base=[], y=[])
    sobrantes = dict(x=[], base=[], y=[], text=[], hover=[])
    etiquetas = []
    for b in plan.barras:
        etiqueta = b.etiqueta + (" (retazo)" if b.fuente.es_inventario else "")
        etiquetas.append(etiqueta)
        posicion = 0
        for numero, p in enumerate(b.piezas, start=1):
            grupo = piezas[nombres[grupo_de(p)]]
            grupo["x"].append(p.longitud_mm)
            grupo["base"].append(posicion)
            grupo["y"].append(etiqueta)
            grupo["text"].append(str(p.longitud_mm))
            grupo["hover"].append(
                f"{p.id_pieza}: {p.longitud_mm} mm<br>{p.cliente}<br>Pide {p.aleacion_minima}, "
                f"sale de {b.fuente.aleacion}"
            )
            posicion += p.longitud_mm
            sin_corte = b.ultima_sin_corte and numero == len(b.piezas)
            if not sin_corte and perdida_corte_mm > 0:
                cortes["x"].append(perdida_corte_mm)
                cortes["base"].append(posicion)
                cortes["y"].append(etiqueta)
                posicion += perdida_corte_mm
        if b.sobrante_mm > 0:
            sobrantes["x"].append(b.sobrante_mm)
            sobrantes["base"].append(posicion)
            sobrantes["y"].append(etiqueta)
            sobrantes["text"].append(f"sobra {b.sobrante_mm}")
            sobrantes["hover"].append(f"Sobrante disponible: {b.sobrante_mm} mm de {b.fuente.aleacion}")

    fig = go.Figure()
    for nombre, g in piezas.items():
        if not g["x"]:
            continue
        fig.add_bar(
            name=nombre, orientation="h", x=g["x"], base=g["base"], y=g["y"],
            text=g["text"], textposition="inside", insidetextanchor="middle",
            textfont=dict(color=TEXTO_SOBRE_COLOR.get(g["color"], "white")),
            hovertext=g["hover"], hoverinfo="text",
            marker=dict(color=g["color"], line=dict(color="white", width=1)),
        )
    fig.add_bar(
        name="Pérdida por corte", orientation="h", x=cortes["x"], base=cortes["base"], y=cortes["y"],
        hovertext=[f"Corte: {perdida_corte_mm} mm"] * len(cortes["x"]), hoverinfo="text",
        marker=dict(color=TINTA),
    )
    fig.add_bar(
        name="Sobrante", orientation="h", x=sobrantes["x"], base=sobrantes["base"],
        y=sobrantes["y"], text=sobrantes["text"], textposition="inside", insidetextanchor="middle",
        textfont=dict(color=TINTA), hovertext=sobrantes["hover"], hoverinfo="text",
        marker=dict(color=SOBRANTE, line=dict(color="white", width=1)),
    )
    if compacta:
        _base(fig, "Plan de corte (mm)", 230 + 40 * len(plan.barras))
        fig.update_layout(margin=dict(l=10, r=10, t=40, b=10),
                          legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0))
    else:
        _base(fig, "Plan de corte por barra (mm)", 150 + 46 * len(plan.barras))
        fig.update_layout(margin=dict(l=10, r=10, t=80, b=10),
                          legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0))
    fig.update_layout(barmode="overlay", bargap=0.35, uniformtext=dict(minsize=9, mode="hide"))
    fig.update_traces(textangle=0)
    fig.update_yaxes(categoryorder="array", categoryarray=etiquetas[::-1], showgrid=False)
    fig.update_xaxes(title_text="Longitud (mm)", rangemode="tozero")
    if longitud_max:
        fig.update_xaxes(range=[0, longitud_max * 1.02])
    return fig


def figura_evolucion(historial: list[dict], objetivo: str) -> go.Figure:
    """Mejor valor y promedio por generación: aptitud A (máximo) o un objetivo C, F, T (mínimo)."""
    convertir = {"A": lambda v: v, "C": mxn, "F": lambda v: v, "T": segundos}[objetivo]
    titulo = {
        "A": "Calificación del plan en cada ronda (aptitud A, más alto es mejor)",
        "C": "Dinero en material en cada ronda (C, MXN)",
        "F": "Pedazos sobrantes en cada ronda (F)", "T": "Tiempo de máquina en cada ronda (T, s)",
    }[objetivo]
    mejor, nombre_mejor = ("max", "Mejor plan de la ronda") if objetivo == "A" else ("min", "Mejor plan de la ronda")
    generaciones = [h["generacion"] for h in historial]
    fig = go.Figure()
    fig.add_scatter(
        name=nombre_mejor, x=generaciones, mode="lines",
        y=[convertir(h[f"{objetivo}_{mejor}"]) for h in historial], line=dict(color=AZUL, width=2),
    )
    fig.add_scatter(
        name="Promedio de la ronda", x=generaciones, mode="lines",
        y=[convertir(h[f"{objetivo}_prom"]) for h in historial], line=dict(color=NARANJA, width=2),
    )
    _base(fig, titulo, 380 if objetivo == "A" else 340)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title_text="Ronda (generación)")
    if objetivo == "F":
        fig.update_yaxes(tickformat=".1f")
    if objetivo == "A":
        fig.update_yaxes(tickformat=".3f", title_text="Calificación")
    return fig


def figura_desglose_tiempo(planes: list[tuple[str, Plan]], t_carga_ms: int, t_corte_ms: int, t_ajuste_ms: int) -> go.Figure:
    """Tiempo de cada plan separado en carga, cortes y ajustes."""
    etiquetas = [etiqueta for etiqueta, _ in planes]
    partes = [
        ("Carga", AZUL, [segundos(t_carga_ms * len(p.barras)) for _, p in planes]),
        ("Cortes", NARANJA, [segundos(t_corte_ms * p.cortes) for _, p in planes]),
        ("Ajustes", AGUA, [segundos(t_ajuste_ms * p.ajustes) for _, p in planes]),
    ]
    fig = go.Figure()
    for nombre, color, valores in partes:
        fig.add_bar(
            name=nombre, x=etiquetas, y=valores, text=[f"{v:g}" for v in valores],
            textposition="inside", textfont=dict(color="white"),
            marker=dict(color=color, line=dict(color="white", width=2)),
        )
    _base(fig, "Desglose del tiempo operativo (s)", 320)
    fig.update_layout(barmode="stack", bargap=0.5)
    fig.update_yaxes(title_text="Segundos")
    return fig


def figura_informe(filas: list[tuple[str, dict]]) -> go.Figure:
    """Ingreso, gasto en material, gasto en maquinaria y utilidad de varios planes (MXN)."""
    etiquetas = [etiqueta for etiqueta, _ in filas]
    series = [
        ("Ingreso", AZUL, "ingreso"),
        ("Material comprado", NARANJA, "material"),
        ("Uso de maquinaria", AGUA, "maquinaria"),
        ("Utilidad", AMARILLO, "utilidad"),
    ]
    fig = go.Figure()
    for nombre, color, clave in series:
        valores = [mxn(inf[clave]) for _, inf in filas]
        fig.add_bar(
            name=nombre, x=etiquetas, y=valores, text=[f"${v:,.0f}" for v in valores],
            textposition="outside", textfont=dict(color=TEXTO),
            marker=dict(color=color, line=dict(color="white", width=2)),
            hovertemplate=f"{nombre}: $%{{y:,.2f}}<extra></extra>",
        )
    _base(fig, "Informe económico por plan (MXN)", 380)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.05,
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1))
    fig.update_yaxes(title_text="MXN", rangemode="tozero")
    return fig


def figura_barras(datos: dict, titulo: str) -> go.Figure:
    """Barras agrupadas para los casos de rendimiento.

    `datos` trae "categorias", "series" (nombre -> valores, en el mismo orden) y "eje".
    """
    colores = [AZUL, NARANJA, AGUA, AMARILLO]
    fig = go.Figure()
    for (nombre, valores), color in zip(datos["series"].items(), colores):
        fig.add_bar(
            name=nombre, x=datos["categorias"], y=valores, text=[f"{v:g}" for v in valores],
            textposition="outside", textfont=dict(color=TEXTO),
            marker=dict(color=color, line=dict(color="white", width=2)),
            hovertemplate=f"{nombre}: %{{y:g}}<extra></extra>",
        )
    _base(fig, titulo, 360)
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.05, showlegend=len(datos["series"]) > 1,
                      legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="left", x=0))
    if not titulo:
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=20, b=10))
    techo = max(max(v) for v in datos["series"].values())
    fig.update_yaxes(title_text=datos["eje"], rangemode="tozero", range=[0, techo * 1.18])
    return fig
