"""Gráficas de la interfaz (Plotly)."""
from __future__ import annotations

from collections import Counter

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
                longitud_max: int | None = None, compacta: bool = False) -> go.Figure:
    """Barras segmentadas: piezas (color por cliente), pérdida por corte y sobrante de cada barra.

    `longitud_max` fija el eje para comparar varios planes con la misma escala.
    `compacta` pone la leyenda abajo, para gráficas angostas en columnas.
    """
    colores = colores_por_cliente(clientes)
    nombres = {c: (c if colores[c] != OTROS else "Otros clientes") for c in clientes}
    # Un grupo por cliente en el orden del pedido, para que la leyenda siga ese orden.
    piezas: dict[str, dict] = {
        nombres[c]: dict(x=[], base=[], y=[], text=[], hover=[], color=colores[c]) for c in clientes
    }
    cortes = dict(x=[], base=[], y=[])
    sobrantes = dict(x=[], base=[], y=[], text=[], hover=[])
    etiquetas = []
    for b in plan.barras:
        etiqueta = b.etiqueta + (" (inventario)" if b.fuente.es_inventario else "")
        etiquetas.append(etiqueta)
        posicion = 0
        for numero, p in enumerate(b.piezas, start=1):
            grupo = piezas[nombres[p.cliente]]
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
        name="Sobrante disponible", orientation="h", x=sobrantes["x"], base=sobrantes["base"],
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
        "A": "Aptitud A = producto de 1/(1 + x/x_ref)", "C": "Costo C (MXN)",
        "F": "Sobrantes F (tramos)", "T": "Tiempo T (s)",
    }[objetivo]
    mejor, nombre_mejor = ("max", "Máximo de la población") if objetivo == "A" else ("min", "Mínimo de la población")
    generaciones = [h["generacion"] for h in historial]
    fig = go.Figure()
    fig.add_scatter(
        name=nombre_mejor, x=generaciones, mode="lines",
        y=[convertir(h[f"{objetivo}_{mejor}"]) for h in historial], line=dict(color=AZUL, width=2),
    )
    fig.add_scatter(
        name="Promedio de la población", x=generaciones, mode="lines",
        y=[convertir(h[f"{objetivo}_prom"]) for h in historial], line=dict(color=NARANJA, width=2),
    )
    _base(fig, titulo, 380 if objetivo == "A" else 340)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title_text="Generación")
    if objetivo == "F":
        fig.update_yaxes(tickformat=".1f")
    if objetivo == "A":
        fig.update_yaxes(tickformat=".3f", title_text="Aptitud")
    return fig


def figura_dispersion(triples: list[tuple], eje_x: str, eje_y: str) -> go.Figure:
    """Compara dos objetivos de los planes no dominados. `triples` viene en (MXN, tramos, s)."""
    indice = {"C": 0, "F": 1, "T": 2}
    nombre = {"C": "Costo C (MXN)", "F": "Sobrantes F (tramos)", "T": "Tiempo T (s)"}
    fig = go.Figure()
    fig.add_scatter(
        x=[t[indice[eje_x]] for t in triples], y=[t[indice[eje_y]] for t in triples],
        mode="markers", marker=dict(color=AZUL, size=11, line=dict(color="white", width=2)),
        hovertext=[f"C = ${t[0]:,.2f}<br>F = {t[1]} tramos<br>T = {t[2]:g} s" for t in triples],
        hoverinfo="text", showlegend=False,
    )
    _base(fig, f"{eje_x} contra {eje_y}", 300)
    fig.update_xaxes(title_text=nombre[eje_x])
    fig.update_yaxes(title_text=nombre[eje_y])
    if eje_x == "F":
        fig.update_xaxes(dtick=1)
    if eje_y == "F":
        fig.update_yaxes(dtick=1)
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


def figura_construccion(estado: list, perdida_corte_mm: int, barra_actual: int) -> go.Figure:
    """Barras a medio construir, en el orden en que se incorporaron las piezas.

    `estado` es la foto de un paso de la traza del decodificador. La última
    pieza de `barra_actual` (numerada desde 1) se resalta.
    """
    grupos = {
        "Pieza ya colocada": dict(color=AZUL, texto="white", x=[], base=[], y=[], text=[]),
        "Pieza recién colocada": dict(color=NARANJA, texto="white", x=[], base=[], y=[], text=[]),
        "Pérdida por corte": dict(color=TINTA, texto="white", x=[], base=[], y=[], text=[]),
        "Tramo restante": dict(color=SOBRANTE, texto=TINTA, x=[], base=[], y=[], text=[]),
    }

    def agregar(nombre, ancho, base, etiqueta, texto=""):
        g = grupos[nombre]
        g["x"].append(ancho); g["base"].append(base); g["y"].append(etiqueta); g["text"].append(texto)

    etiquetas = []
    for numero, (fuente, piezas, restante) in enumerate(estado, start=1):
        etiqueta = f"Barra {numero} · {fuente.id}"
        etiquetas.append(etiqueta)
        posicion = 0
        for orden, pieza in enumerate(piezas, start=1):
            reciente = numero == barra_actual and orden == len(piezas)
            agregar("Pieza recién colocada" if reciente else "Pieza ya colocada",
                    pieza.longitud_mm, posicion, etiqueta, f"{pieza.id_pieza} · {pieza.longitud_mm}")
            posicion += pieza.longitud_mm
            lleno_exacto = restante == 0 and orden == len(piezas) and posicion == fuente.longitud_mm
            if not lleno_exacto and perdida_corte_mm > 0:
                agregar("Pérdida por corte", perdida_corte_mm, posicion, etiqueta)
                posicion += perdida_corte_mm
        if restante > 0:
            agregar("Tramo restante", restante, posicion, etiqueta, f"quedan {restante}")

    fig = go.Figure()
    for nombre, g in grupos.items():
        fig.add_bar(
            name=nombre, orientation="h", x=g["x"], base=g["base"], y=g["y"], text=g["text"],
            textposition="inside", insidetextanchor="middle", textfont=dict(color=g["texto"]),
            hoverinfo="skip", marker=dict(color=g["color"], line=dict(color="white", width=1)),
        )
    _base(fig, "Barras en construcción (mm)", 150 + 46 * len(estado))
    fig.update_layout(
        barmode="overlay", bargap=0.35, margin=dict(l=10, r=10, t=80, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        uniformtext=dict(minsize=9, mode="hide"),
    )
    fig.update_traces(textangle=0)
    fig.update_yaxes(categoryorder="array", categoryarray=etiquetas[::-1], showgrid=False)
    fig.update_xaxes(title_text="Longitud (mm)", rangemode="tozero")
    return fig


def figura_animacion(instantaneas: list[list[tuple]], eje_x: str, eje_y: str) -> go.Figure:
    """Población generación por generación en el plano de dos objetivos.

    Cada punto es un grupo de individuos con los mismos valores; su tamaño crece
    con la cantidad de individuos. Se distingue el primer frente del resto.
    """
    indice = {"C": 0, "F": 1, "T": 2}
    nombre = {"C": "Costo C (MXN)", "F": "Sobrantes F (tramos)", "T": "Tiempo T (s)"}
    convertir = {"C": mxn, "F": lambda v: v, "T": segundos}
    ix, iy, cx, cy = indice[eje_x], indice[eje_y], convertir[eje_x], convertir[eje_y]

    total = len(instantaneas)
    paso = max(1, (total - 1) // 100)  # como mucho unos 100 cuadros
    generaciones = sorted(set(range(0, total, paso)) | {total - 1})

    def trazas(generacion: int) -> list:
        cuenta = Counter((cx(o[ix]), cy(o[iy]), rango == 1) for o, rango in instantaneas[generacion])
        resultado = []
        for primer_frente, etiqueta, color in ((False, "Dominados", "#a3a299"), (True, "Primer frente", AZUL)):
            puntos = [(x, y, n) for (x, y, frente), n in cuenta.items() if frente == primer_frente]
            resultado.append(go.Scatter(
                name=etiqueta, mode="markers",
                x=[p[0] for p in puntos], y=[p[1] for p in puntos],
                marker=dict(color=color, size=[min(8 + 4 * p[2] ** 0.5, 40) for p in puntos],
                            line=dict(color="white", width=2), opacity=0.9),
                hovertext=[f"{p[2]} individuo(s)<br>{eje_x} = {p[0]:g}<br>{eje_y} = {p[1]:g}" for p in puntos],
                hoverinfo="text",
            ))
        return resultado

    xs = [cx(o[ix]) for foto in instantaneas for o, _ in foto]
    ys = [cy(o[iy]) for foto in instantaneas for o, _ in foto]
    margen_x = (max(xs) - min(xs)) * 0.08 or 1
    margen_y = (max(ys) - min(ys)) * 0.08 or 1

    fig = go.Figure(
        data=trazas(generaciones[0]),
        frames=[go.Frame(data=trazas(g), name=str(g)) for g in generaciones],
    )
    _base(fig, f"Población por generación: {eje_x} contra {eje_y}", 520)
    fig.update_xaxes(title_text=nombre[eje_x], range=[min(xs) - margen_x, max(xs) + margen_x])
    fig.update_yaxes(title_text=nombre[eje_y], range=[min(ys) - margen_y, max(ys) + margen_y])
    fig.update_layout(
        margin=dict(l=10, r=10, t=50, b=110),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1),
        updatemenus=[dict(
            type="buttons", direction="left", x=0, y=-0.32, xanchor="left", yanchor="top", showactive=False,
            buttons=[
                dict(label="Reproducir", method="animate",
                     args=[None, dict(frame=dict(duration=150, redraw=False), transition=dict(duration=100),
                                      fromcurrent=True)]),
                dict(label="Pausa", method="animate",
                     args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")]),
            ],
        )],
        sliders=[dict(
            x=0.2, len=0.8, y=-0.25, yanchor="top",
            currentvalue=dict(prefix="Generación "),
            steps=[dict(label=str(g), method="animate",
                        args=[[str(g)], dict(frame=dict(duration=0, redraw=False), mode="immediate")])
                   for g in generaciones],
        )],
    )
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
