"""Interfaz de CorteGen. Se abre con:  streamlit run app.py"""
import json
import random

import pandas as pd
import streamlit as st
import streamlit.components.v1 as componentes

from cortegen import __version__
from cortegen.aptitud import aptitud, rangos, referencias_aptitud
from cortegen.casos import ejecutar_casos
from cortegen.decodificador import FAMILIAS, decodificar, describir_paso
from cortegen.graficas import (
    figura_animacion, figura_construccion, figura_desglose_tiempo, figura_dispersion,
    figura_barras, figura_evolucion, figura_informe, figura_plan,
)
from cortegen.modelo import COMPRA, ErrorDeValidacion, crear_problema
from cortegen.nsga2 import APTITUD, DOMINANCIA, ConfigAG, cruce_uniforme, ejecutar_ag
from cortegen.pedidos import cargar_datos, generar_pedido
from cortegen.plan import firma_fisica, informe_economico, operaciones, verificar_plan
from cortegen.rendimiento import ejecutar_casos as ejecutar_rendimiento
from cortegen.referencias import (
    MAX_PIEZAS_EXACTO, busqueda_aleatoria, cobertura, first_fit_decreasing, frente_exacto,
)
from cortegen.taller import datos_simulacion, html_taller
from cortegen.taller3d import datos_3d, html_taller3d
from cortegen.resultados import (
    csv_hoja_de_corte, csv_resultados, exportar_json, fila_resumen, hoja_de_corte,
    seleccionar_tres, tabla_barras, tabla_informe, triple_legible,
)

st.set_page_config(page_title="CorteGen", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
  /* Tokens del sistema de diseño (design-system/cortegen/pages/interfaz.md) */
  :root {
    --cg-primario: #334155; --cg-primario-osc: #1E293B; --cg-secundario: #475569;
    --cg-fondo: #F8FAFC; --cg-tarjeta: #FFFFFF; --cg-tenue: #F1F5F9; --cg-borde: #E2E8F0;
    --cg-texto: #0F172A; --cg-texto-suave: #475569; --cg-exito: #047857;
    --cg-sombra-sm: 0 1px 2px rgba(15, 23, 42, 0.06); --cg-sombra-md: 0 4px 10px rgba(15, 23, 42, 0.08);
    --cg-transicion: 180ms ease;
  }
  /* Tarjetas de indicadores: densas, número en fuente monoespaciada para comparar cifras */
  [data-testid="stMetric"] { background: var(--cg-tarjeta); border: 1px solid var(--cg-borde);
    border-left: 4px solid var(--cg-primario); border-radius: 8px; padding: 10px 12px;
    box-shadow: var(--cg-sombra-sm); transition: box-shadow var(--cg-transicion); }
  [data-testid="stMetric"]:hover { box-shadow: var(--cg-sombra-md); }
  [data-testid="stMetricLabel"] p { color: var(--cg-texto-suave); font-size: 0.95rem; font-weight: 500; }
  [data-testid="stMetricValue"] { font-family: "Fira Sans", sans-serif; font-variant-numeric: tabular-nums;
    font-size: 1.9rem; font-weight: 600; color: var(--cg-texto); }
  [data-testid="stSidebar"] { border-right: 1px solid var(--cg-borde); }
  [data-testid="stSidebar"] h3 { font-size: 0.95rem; letter-spacing: 0.02em; }
  /* Pestañas: letra grande; la activa se marca con texto en negrita y subrayado, no solo con color */
  [role="tablist"] { gap: 4px; border-bottom: 1px solid var(--cg-borde); }
  [role="tab"] { padding: 10px 16px; border-radius: 8px 8px 0 0; cursor: pointer;
    transition: background-color var(--cg-transicion), color var(--cg-transicion); }
  [role="tab"]:hover { background: var(--cg-tenue); }
  [role="tab"] p { font-size: 1.15rem !important; }
  [role="tab"][aria-selected="true"] p { font-weight: 700; color: var(--cg-texto); }
  /* Todo lo que se puede presionar muestra la mano y cambia con transición */
  button, [role="tab"], [role="radio"], [role="checkbox"], [data-baseweb="select"], label[data-baseweb],
  [data-testid="stExpander"] summary { cursor: pointer; }
  button { transition: background-color var(--cg-transicion), border-color var(--cg-transicion),
    box-shadow var(--cg-transicion) !important; }
  /* Foco visible para quien navega con teclado */
  button:focus-visible, [role="tab"]:focus-visible, a:focus-visible, summary:focus-visible,
  input:focus-visible, textarea:focus-visible, [tabindex]:focus-visible {
    outline: 2px solid var(--cg-primario) !important; outline-offset: 2px; box-shadow: 0 0 0 4px rgba(51, 65, 85, 0.18) !important; }
  [data-testid="stExpander"] details { border-color: var(--cg-borde); border-radius: 8px; background: var(--cg-tarjeta); }
  [data-testid="stDataFrame"], [data-testid="stTable"] { border-radius: 8px; }
  /* Portada */
  .portada { background: linear-gradient(100deg, var(--cg-primario-osc) 0%, var(--cg-primario) 55%, var(--cg-secundario) 100%);
    color: #FFFFFF; border-radius: 12px; padding: 14px 20px; margin-bottom: 10px; box-shadow: var(--cg-sombra-md);
    position: relative; overflow: hidden; }
  .portada::after { content: ""; position: absolute; inset: 0; pointer-events: none;
    background: repeating-linear-gradient(90deg, transparent 0 46px, rgba(255,255,255,0.05) 46px 48px); }
  .portada h1 { color: #FFFFFF; margin: 0; padding: 0; font-size: 1.8rem; letter-spacing: -0.01em; }
  .portada p { margin: 6px 0 0 0; color: #E2E8F0; font-size: 1.1rem; max-width: 900px; line-height: 1.5; }
  .pasos { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; position: relative; z-index: 1; }
  .pasos span { display: inline-flex; align-items: center; gap: 6px; background: rgba(255,255,255,0.10);
    border: 1px solid rgba(255,255,255,0.28); border-radius: 999px; padding: 3px 12px 3px 4px; font-size: 0.95rem; color: #F8FAFC; }
  .pasos b { display: inline-grid; place-items: center; width: 24px; height: 24px; border-radius: 999px;
    background: #F8FAFC; color: var(--cg-primario-osc); font: 600 0.85rem "Fira Code", monospace; }
  /* Recuadros que guían a quien usa la app por primera vez */
  .guia { background: var(--cg-tarjeta); border: 1px solid var(--cg-borde); border-left: 4px solid var(--cg-secundario);
    border-radius: 8px; padding: 12px 16px; margin: 4px 0 14px 0; font-size: 1.05rem; line-height: 1.55; }
  .veredicto { background: #ECFDF5; border: 1px solid #A7F3D0; border-left: 5px solid var(--cg-exito); border-radius: 10px;
    padding: 14px 18px; margin: 4px 0 16px 0; font-size: 1.12rem; line-height: 1.6; color: var(--cg-texto); }
  .veredicto .titulo { font-size: 1.35rem; font-weight: 700; color: #065F46; margin-bottom: 4px; }
  [data-testid="stCaptionContainer"] { font-size: 0.95rem; color: var(--cg-texto-suave); }
  [data-testid="stExpander"] summary p { font-size: 1.02rem; font-weight: 500; }
  [data-testid="stBaseButton-primary"] { min-height: 52px; font-size: 1.15rem; font-weight: 600; }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { transition: none !important; animation: none !important; scroll-behavior: auto !important; }
  }
</style>
""", unsafe_allow_html=True)

DATOS = cargar_datos()
ESCENARIOS = DATOS["escenarios"]
PARAMETROS = DATOS["parametros"]

COLUMNAS = {
    "materiales": ["aleacion", "nivel"],
    "catalogo": ["id", "perfil", "aleacion", "longitud_mm", "precio_mxn"],
    "inventario": ["id", "perfil", "aleacion", "longitud_mm", "cantidad"],
    "pedido": ["cliente", "perfil", "longitud_mm", "cantidad", "aleacion_minima", "precio_venta_mxn"],
}
TIPOS = {
    "nivel": "Int64", "longitud_mm": "Int64", "cantidad": "Int64",
    "precio_mxn": "float64", "precio_venta_mxn": "float64",
}


def tabla(nombre: str, filas: list) -> pd.DataFrame:
    """DataFrame con las columnas y tipos de cada tabla de entrada."""
    columnas = COLUMNAS[nombre]
    datos = pd.DataFrame(
        [[f[c] for c in columnas] for f in filas] if filas and isinstance(filas[0], dict) else filas,
        columns=columnas,
    )
    for columna in columnas:
        datos[columna] = datos[columna].astype(TIPOS.get(columna, "string"))
    return datos


def cargar_escenario(escenario: dict) -> None:
    for nombre, llave in (("materiales", "materiales"), ("catalogo", "catalogo"),
                          ("inventario", "inventario"), ("pedido", "pedido")):
        st.session_state.tablas[nombre] = tabla(nombre, escenario[llave])
    st.session_state.version += 1  # obliga a redibujar las tablas editables
    st.session_state.salida = None


def filas_de(datos: pd.DataFrame) -> list[tuple]:
    """Quita los renglones totalmente vacíos y devuelve tuplas simples."""
    limpia = datos.dropna(how="all")
    return [tuple(None if pd.isna(v) else v for v in fila) for fila in limpia.itertuples(index=False)]


if "tablas" not in st.session_state:
    st.session_state.tablas = {}
    st.session_state.version = 0
    st.session_state.escenario = ESCENARIOS[0]["nombre"]
    cargar_escenario(ESCENARIOS[0])


# ---------------------------------------------------------------- barra lateral
# Aquí solo van los ajustes. Quien usa la app por primera vez no necesita tocarlos: ya traen los valores de la propuesta.
with st.sidebar:
    st.markdown("### Ajustes")
    st.caption("No hace falta cambiar nada para probar la app. Estos valores son los de la propuesta.")
    with st.expander("Máquina de corte", expanded=True):
        perdida = st.number_input("Lo que se come el disco en cada corte (mm)", min_value=0,
                                  value=PARAMETROS["perdida_por_corte_mm"], step=1)
        t_carga = st.number_input("Segundos para subir una barra a la mesa", min_value=0.0,
                                  value=float(PARAMETROS["tiempo_carga_s"]), step=1.0)
        t_corte = st.number_input("Segundos por cada corte", min_value=0.0,
                                  value=float(PARAMETROS["tiempo_corte_s"]), step=1.0)
        t_ajuste = st.number_input("Segundos para cambiar la medida del tope", min_value=0.0,
                                   value=float(PARAMETROS["tiempo_ajuste_s"]), step=1.0)
        tarifa = st.number_input("Costo de usar la máquina (MXN por hora)", min_value=0.0,
                                 value=float(PARAMETROS["tarifa_maquina_mxn_h"]), step=10.0,
                                 help="Se usa en el informe económico para el gasto en maquinaria.")

    with st.expander("Algoritmo genético (técnico)"):
        poblacion = st.number_input("Población: planes que se prueban en cada ronda", min_value=3, value=50, step=1)
        generaciones = st.number_input("Generaciones: rondas de mejora", min_value=0, value=200, step=10)
        p_cruce = st.slider("Probabilidad de cruce por pareja", 0.0, 1.0, 0.8, 0.05)
        mutacion_auto = st.checkbox("Mutación 1/(4N) por gen", value=True,
                                    help="En promedio muta un gen por hijo. N es el total de piezas.")
        p_mutacion = None
        if not mutacion_auto:
            p_mutacion = st.slider("Probabilidad de mutación por gen", 0.0, 1.0, 0.01, 0.005, format="%.3f")
        modo = st.radio(
            "Selección de padres y sobrevivientes",
            [DOMINANCIA, APTITUD], key="modo_seleccion",
            format_func=lambda m: "NSGA-II (dominancia)" if m == DOMINANCIA else "Aptitud escalar",
            help="NSGA-II conserva planes con compromisos distintos. La aptitud escalar se concentra en el mejor "
                 "compromiso según la fórmula A. En los dos modos se calcula la aptitud y nunca se pierde el mejor plan.",
        )
        semilla = st.number_input("Semilla (para repetir el mismo resultado)", min_value=0, value=42, step=1)

    with st.expander("Comparaciones extra (técnico)"):
        con_aleatoria = st.checkbox("Búsqueda aleatoria con el mismo presupuesto", value=True)
        con_exacto = st.checkbox(f"Frente exacto (hasta {MAX_PIEZAS_EXACTO} piezas)", value=True)
    st.caption(f"CorteGen versión {__version__}")

st.markdown("""
<div class="portada">
  <h1>CorteGen</h1>
  <p>Te dice cómo cortar las barras de aluminio para surtir los pedidos gastando menos material,
  dejando menos sobrantes y usando menos tiempo de máquina.</p>
  <div class="pasos"><span><b>1</b>Revisa el pedido</span><span><b>2</b>Calcula el mejor plan</span>
  <span><b>3</b>Mira el plan que conviene</span><span><b>4</b>Míralo en el taller</span></div>
</div>
""", unsafe_allow_html=True)

pestana_datos, pestana_resultados, pestana_taller, pestana_funciona = st.tabs(
    ["1 · Pedido", "2 · Mejor plan", "3 · Taller", "4 · Cómo funciona (técnico)"]
)
with pestana_resultados:
    pestana_planes = st.container()
    pestana_exportar = st.container()

# "Cómo funciona" muestra una sección a la vez: así la pantalla no se amontona y solo se calcula lo que se ve.
SECCIONES = ["Modelo", "Paso a paso", "Evolución", "Comparación", "Casos límite", "Rendimiento"]
with pestana_funciona:
    st.markdown('<div class="guia">Esta parte explica <b>cómo funciona por dentro</b>: las fórmulas, cómo aprende '
                'el algoritmo y las pruebas que demuestran que funciona. Elige una sección.</div>',
                unsafe_allow_html=True)
    seccion = st.segmented_control("Sección", SECCIONES, default="Modelo", key="seccion",
                                   label_visibility="collapsed") or "Modelo"
    contenedor_seccion = st.container()

# ------------------------------------------------------------------------- datos
with pestana_datos:
    st.markdown('<div class="guia"><b>¿Qué hay aquí?</b> Lo que piden los clientes y lo que tiene el taller. '
                'Ya viene un ejemplo listo: si es tu primera vez, baja y presiona <b>«Calcular el mejor plan»</b>.'
                '</div>', unsafe_allow_html=True)
    izquierda, derecha = st.columns([3, 1], vertical_alignment="bottom")
    with izquierda:
        nombre_escenario = st.selectbox("Ejemplo a usar", [e["nombre"] for e in ESCENARIOS],
                                        index=[e["nombre"] for e in ESCENARIOS].index(st.session_state.escenario))
    with derecha:
        if st.button("Cargar escenario", width="stretch", help="Cambia las tablas por las del ejemplo elegido."):
            st.session_state.escenario = nombre_escenario
            cargar_escenario(next(e for e in ESCENARIOS if e["nombre"] == nombre_escenario))
    st.caption(next(e for e in ESCENARIOS if e["nombre"] == nombre_escenario)["descripcion"])
    version = st.session_state.version

    st.subheader("¿Qué piden los clientes?")
    st.caption("Cada renglón es una medida que pide un cliente. Puedes cambiar los números o agregar renglones "
               "al final de la tabla.")
    pedido_editado = st.data_editor(
        st.session_state.tablas["pedido"], num_rows="dynamic", width="stretch", key=f"pedido_{version}",
        column_config={
            "cliente": st.column_config.TextColumn("Cliente"),
            "perfil": st.column_config.TextColumn("Tipo de perfil"),
            "longitud_mm": st.column_config.NumberColumn("Medida (mm)", min_value=1, step=1),
            "cantidad": st.column_config.NumberColumn("Cuántas piezas", min_value=1, step=1),
            "aleacion_minima": st.column_config.TextColumn("Calidad mínima",
                                                           help="Aleación de aluminio que pide el cliente."),
            "precio_venta_mxn": st.column_config.NumberColumn("Precio de venta por pieza (MXN)", min_value=0.0,
                                                              format="%.2f"),
        },
    )
    total = int(pd.to_numeric(pedido_editado["cantidad"], errors="coerce").fillna(0).sum())
    resumen_1, resumen_2, resumen_3 = st.columns(3)
    resumen_1.metric("Piezas del pedido", total)
    resumen_2.metric("Clientes", pedido_editado["cliente"].dropna().nunique())
    resumen_3.metric("Medidas distintas", pd.to_numeric(pedido_editado["longitud_mm"], errors="coerce").nunique())
    if total > 300:
        st.warning("Con más de 300 piezas el cálculo puede tardar más de 20 segundos.")
    with st.expander("Inventar un pedido al azar"):
        g1, g2, g3, g4 = st.columns(4)
        lineas = g1.number_input("Renglones", min_value=1, value=6, step=1)
        largo_min = g2.number_input("Medida mínima (mm)", min_value=1, value=300, step=50)
        largo_max = g3.number_input("Medida máxima (mm)", min_value=1, value=2500, step=50)
        clientes = g4.number_input("Clientes", min_value=1, value=2, step=1)
        cant_min = g1.number_input("Piezas mínimas por renglón", min_value=1, value=1, step=1)
        cant_max = g2.number_input("Piezas máximas por renglón", min_value=1, value=5, step=1)
        venta_m = g3.number_input("Precio de venta (MXN por metro)", min_value=0.0, value=130.0, step=5.0)
        semilla_pedido = g4.number_input("Semilla del pedido", min_value=0, value=7, step=1)
        pedir_aleatorio = st.button("Generar pedido")

    st.subheader("¿Qué tiene el taller?")
    st.caption("Esto es la base de conocimiento del sistema: qué barras se pueden comprar, qué pedazos hay "
               "guardados y qué calidades de aluminio existen. Ábrelo si quieres verlo o cambiarlo.")
    with st.expander("Barras que se pueden comprar"):
        st.caption("Barras nuevas de la tienda. Se pueden comprar las que hagan falta.")
        catalogo_editado = st.data_editor(
            st.session_state.tablas["catalogo"], num_rows="dynamic", width="stretch", key=f"catalogo_{version}",
            column_config={
                "id": st.column_config.TextColumn("Clave"),
                "perfil": st.column_config.TextColumn("Tipo de perfil"),
                "aleacion": st.column_config.TextColumn("Calidad (aleación)"),
                "longitud_mm": st.column_config.NumberColumn("Largo (mm)", min_value=1, step=1),
                "precio_mxn": st.column_config.NumberColumn("Precio (MXN)", min_value=0.01, format="%.2f"),
            },
        )
    with st.expander("Pedazos guardados (retazos)"):
        st.caption("Sobrantes de trabajos anteriores. Ya están pagados, así que usarlos no cuesta, pero hay pocos.")
        inventario_editado = st.data_editor(
            st.session_state.tablas["inventario"], num_rows="dynamic", width="stretch", key=f"inventario_{version}",
            column_config={
                "id": st.column_config.TextColumn("Clave"),
                "perfil": st.column_config.TextColumn("Tipo de perfil"),
                "aleacion": st.column_config.TextColumn("Calidad (aleación)"),
                "longitud_mm": st.column_config.NumberColumn("Largo (mm)", min_value=1, step=1),
                "cantidad": st.column_config.NumberColumn("Cuántos hay", min_value=0, step=1),
            },
        )
    with st.expander("Calidades de aluminio"):
        st.caption("Mientras más alto el nivel, mejor el aluminio. Una pieza puede salir de la calidad que pidió "
                   "el cliente o de una mejor, nunca de una peor.")
        materiales_editados = st.data_editor(
            st.session_state.tablas["materiales"], num_rows="dynamic", width="stretch", key=f"materiales_{version}",
            column_config={
                "aleacion": st.column_config.TextColumn("Aleación"),
                "nivel": st.column_config.NumberColumn("Nivel", min_value=1, step=1, help="Mayor número, mejor material."),
            },
        )

    if pedir_aleatorio:
        try:
            nuevo = generar_pedido(
                filas_de(materiales_editados), filas_de(catalogo_editado), int(lineas), int(largo_min),
                int(largo_max), int(cant_min), int(cant_max), int(clientes), float(venta_m),
                int(semilla_pedido), int(perdida),
            )
            st.session_state.tablas["materiales"] = materiales_editados
            st.session_state.tablas["catalogo"] = catalogo_editado
            st.session_state.tablas["inventario"] = inventario_editado
            st.session_state.tablas["pedido"] = tabla("pedido", nuevo)
            st.session_state.version += 1
            st.rerun()
        except ErrorDeValidacion as error:
            for mensaje in error.errores:
                st.error(mensaje)

    st.divider()
    ejecutar = st.button("Calcular el mejor plan", type="primary", width="stretch")
    st.caption("Tarda unos segundos. Cuando termine, ve a la pestaña «2 · Mejor plan». Los datos de la máquina y del "
               "algoritmo están en el menú de ajustes de la izquierda (flecha » arriba a la izquierda).")
    zona_progreso = st.container()


def armar_problema():
    return crear_problema(
        filas_de(materiales_editados), filas_de(catalogo_editado), filas_de(inventario_editado),
        filas_de(pedido_editado), perdida, t_carga, t_corte, t_ajuste, tarifa,
    )


# ------------------------------------------------------------------------ modelo
if seccion == "Modelo":
    with contenedor_seccion:
        st.subheader("Variables de decisión")
        st.write(
            "Son los valores que mueve el algoritmo genético. Cada pieza tiene cuatro claves entre 0 y 1; "
            "el decodificador las convierte siempre de la misma forma en decisiones físicas."
        )
        st.dataframe(pd.DataFrame([
            {"Clave": "p_i", "Decide": "Orden: en qué turno se coloca la pieza i (menor clave, antes)."},
            {"Clave": "a_i", "Decide": "Barra: en cuál de las barras abiertas compatibles donde cabe va la pieza, o abrir otra."},
            {"Clave": "m_i", "Decide": "Material: al abrir una barra, qué aleación usar entre la pedida y las mejores."},
            {"Clave": "s_i", "Decide": "Presentación: al abrir, qué longitud comercial comprar o qué retazo del inventario tomar."},
        ]), hide_index=True, width="stretch")
        st.latex(r"x = [\,p_1..p_N,\; a_1..a_N,\; m_1..m_N,\; s_1..s_N\,],\qquad 0 \le x_k < 1,\qquad"
                 r"\text{opción elegida} = \lfloor x_k \cdot \text{número de opciones} \rfloor")
        st.write("La cantidad de barras no es variable de decisión: es un resultado de las claves.")

        st.subheader("Variables a optimizar y objetivos (las tres se minimizan)")
        st.latex(r"C = \sum_{j=1}^{B} \text{precio}(b_j) \qquad \text{(los retazos del inventario valen 0)}")
        st.latex(r"F = \sum_{j=1}^{B} [\, r_j > 0 \,] \qquad r_j = \text{tramo que sobra en la barra } j")
        st.latex(r"T = t_{carga}\,B + t_{corte}\,N_c + t_{ajuste}\,N_a")
        st.caption("B = barras usadas, N_c = cortes, N_a = cambios de medida del tope.")

        st.subheader("Función de aptitud")
        st.latex(r"A = \frac{1}{1 + C/C_{ref}} \cdot \frac{1}{1 + F/F_{ref}} \cdot \frac{1}{1 + T/T_{ref}}")
        st.write(
            "Como los tres objetivos se minimizan, cada uno entra con su inversa y se multiplican. El 1 evita dividir "
            "entre cero. Las referencias son los valores que logra la regla sencilla First Fit Decreasing en el mismo "
            "pedido, para que un 10 % de ahorro en costo valga lo mismo que un 10 % en tiempo. Si un plan domina a otro, "
            "su aptitud es mayor: la aptitud nunca contradice la comparación por dominancia."
        )

        st.subheader("Restricciones")
        st.latex(r"\text{cada pieza aparece exactamente una vez}\qquad \text{perfil}(b_j) = \text{perfil}(i)"
                 r"\qquad \text{nivel}(b_j) \ge \text{nivel mínimo}(i)")
        st.latex(r"\sum_{i \in b_j} l_i + k \cdot \text{cortes}_j + r_j = L_{b_j},\quad r_j \ge 0"
                 r"\qquad \text{usos}(\text{retazo}) \le \text{existencias}")
        st.caption("l_i = longitud de la pieza, k = pérdida por corte, L = longitud de la barra. "
                   "Una pieza cabe si mide exactamente lo que queda o si cabe junto con los k mm del corte.")

        st.subheader("Rango de valores de cada variable con los datos actuales")
        try:
            problema_actual = armar_problema()
        except ErrorDeValidacion as error:
            st.warning("Los datos tienen errores; corrígelos en la pestaña Pedido para ver los rangos.")
            for mensaje in error.errores:
                st.error(mensaje)
        else:
            st.dataframe(pd.DataFrame(rangos(problema_actual)), hide_index=True, width="stretch")
            c_ref, f_ref, t_ref = triple_legible(referencias_aptitud(problema_actual))
            st.write(f"Referencias para este pedido (plan FFD): C_ref = ${c_ref:,.2f}, F_ref = {f_ref} tramos, "
                     f"T_ref = {t_ref:g} s.")

        st.subheader("Estructuras de datos")
        st.write(
            "El cromosoma es una lista de 4N números reales. Las piezas, las barras (fuentes) y los planes son "
            "registros inmutables (dataclasses). Las aleaciones son un diccionario aleación → nivel. Para cada pieza "
            "se precalcula la lista de fuentes compatibles donde cabe. Las existencias de los retazos se llevan en un "
            "diccionario que el decodificador va descontando. El detalle está en docs/MODELO.md."
        )

# --------------------------------------------------------------------- ejecución
if ejecutar:
    with zona_progreso:
        try:
            problema = armar_problema()
            config = ConfigAG(int(poblacion), int(generaciones), float(p_cruce), p_mutacion, int(semilla), modo)
            config.validar()
        except ErrorDeValidacion as error:
            st.session_state.salida = None
            for mensaje in error.errores:
                st.error(mensaje)
        else:
            barra = st.progress(0.0, text="Buscando el mejor plan...")
            resultado = ejecutar_ag(
                problema, config,
                al_avanzar=lambda g, total: barra.progress((g + 1) / (total + 1),
                                                           text=f"Buscando el mejor plan: ronda {g} de {total}"),
            )
            barra.empty()
            salida = {
                "problema": problema,
                "resultado": resultado,
                "tres": seleccionar_tres(resultado.poblacion),
                "ffd": first_fit_decreasing(problema),
                "aleatoria": None,
                "exacto": None,
            }
            if con_aleatoria:
                with st.spinner("Comparando con una búsqueda al azar..."):
                    salida["aleatoria"] = busqueda_aleatoria(problema, resultado.evaluaciones, config.semilla)
            if con_exacto and problema.n <= MAX_PIEZAS_EXACTO:
                with st.spinner("Calculando todas las soluciones posibles para comparar..."):
                    salida["exacto"] = frente_exacto(problema)
            st.session_state.salida = salida
            st.success("Listo. Abre la pestaña «2 · Mejor plan» para ver el resultado.")

salida = st.session_state.salida
SIN_RESULTADOS = "Todavía no hay resultados. Ve a la pestaña «1 · Pedido» y presiona «Calcular el mejor plan»."


def comparacion_como_dict(salida) -> dict:
    """Resumen de la comparación con las referencias, para pantalla y exportación."""
    ag = salida["resultado"].frente_archivo
    ffd = salida["ffd"].objetivos
    datos = {
        "ag_no_dominados_C_F_T": [list(triple_legible(t)) for t in ag],
        "ffd_C_F_T": list(triple_legible(ffd)),
        "ffd_dominado_por_ag": any(all(a <= b for a, b in zip(t, ffd)) and t != ffd for t in ag),
        "ffd_presente_en_ag": ffd in ag,
        "ag_dominado_por_ffd": cobertura([ffd], ag),
    }
    if salida["aleatoria"]:
        aleatoria = salida["aleatoria"]["frente"]
        datos["aleatoria_no_dominados_C_F_T"] = [list(triple_legible(t)) for t in aleatoria]
        datos["cobertura_ag_sobre_aleatoria"] = cobertura(ag, aleatoria)
        datos["cobertura_aleatoria_sobre_ag"] = cobertura(aleatoria, ag)
        datos["coincidencias_ag_aleatoria"] = len(set(ag) & set(aleatoria))
    if salida["exacto"] is not None:
        exacto = salida["exacto"]
        datos["frente_exacto_C_F_T"] = [list(triple_legible(t)) for t in exacto]
        datos["fraccion_del_exacto_recuperada_por_ag"] = len(set(ag) & set(exacto)) / len(exacto)
        if salida["aleatoria"]:
            datos["fraccion_del_exacto_recuperada_por_aleatoria"] = (
                len(set(salida["aleatoria"]["frente"]) & set(exacto)) / len(exacto)
            )
    return datos


def tabla_triples(triples, referencias=None) -> pd.DataFrame:
    filas = []
    for t in triples:
        costo, sobrantes, tiempo = triple_legible(t)
        fila = {"Costo C (MXN)": costo, "Sobrantes F (tramos)": sobrantes, "Tiempo T (s)": tiempo}
        if referencias:
            fila["Aptitud A"] = round(aptitud(t, referencias), 4)
        filas.append(fila)
    return pd.DataFrame(filas)


def texto_objetivos(plan) -> str:
    costo, sobrantes, tiempo = triple_legible(plan.objetivos)
    return f"C = ${costo:,.2f}, F = {sobrantes} sobrantes, T = {tiempo:g} s"


def mostrar_comprobaciones(problema, plan) -> None:
    chequeo = verificar_plan(problema, plan)
    for clave, texto in (
        ("cantidades_ok", "Se obtienen exactamente las piezas del pedido"),
        ("compatibilidad_ok", "Cada pieza sale de su perfil y de su aleación o una mejor"),
        ("existencias_ok", "No se usan más retazos de los que hay en inventario"),
        ("capacidad_ok", "Ninguna barra excede su longitud"),
        ("balance_por_barra_ok", "Balance de material correcto en cada barra"),
        ("balance_global_ok", "Balance global de material correcto"),
    ):
        st.write(("Correcto: " if chequeo[clave] else "ERROR: ") + texto)
    st.write(
        f"{chequeo['material_total_mm']} mm de barras = {chequeo['material_piezas_mm']} en piezas "
        f"+ {chequeo['perdida_cortes_mm']} de cortes + {chequeo['sobrante_total_mm']} de sobrantes."
    )


def duracion(segundos: float) -> str:
    """9 min 20 s en lugar de 560 s."""
    minutos, resto = divmod(round(segundos), 60)
    return f"{minutos} min {resto} s" if minutos else f"{resto} s"


def comparacion_en_palabras(r, f) -> str:
    """Diferencias del plan recomendado contra la forma sencilla, dichas como en el taller."""
    partes = []
    if r[0] < f[0]:
        partes.append(f"ahorra ${f[0] - r[0]:,.0f} en material")
    elif r[0] > f[0]:
        partes.append(f"gasta ${r[0] - f[0]:,.0f} más en material")
    if r[1] < f[1]:
        partes.append(f"deja {f[1] - r[1]} pedazo{'s' if f[1] - r[1] > 1 else ''} sobrante{'s' if f[1] - r[1] > 1 else ''} menos")
    elif r[1] > f[1]:
        partes.append(f"deja {r[1] - f[1]} sobrante{'s' if r[1] - f[1] > 1 else ''} más")
    if r[2] < f[2]:
        partes.append(f"termina {duracion(f[2] - r[2])} antes")
    elif r[2] > f[2]:
        partes.append(f"tarda {duracion(r[2] - f[2])} más")
    if not partes:
        return "Sale igual que la forma sencilla de cortar: en este pedido no había nada que mejorar."
    texto = ", ".join(partes[:-1]) + (" y " if len(partes) > 1 else "") + partes[-1]
    return f"Comparado con la forma sencilla de cortar, {texto}."


def mostrar_opcion(problema, plan, numero: int) -> None:
    """Todo lo de un plan, de lo más visual a lo más detallado."""
    st.markdown("**Así se cortan las barras.** Cada fila es una barra; cada color es un cliente; "
                "lo gris del final es lo que sobra y las barras rayadas son retazos guardados.")
    st.plotly_chart(figura_plan(plan, problema.perdida_corte_mm, problema.clientes), width="stretch",
                    key=f"plan_{numero}")
    st.markdown("**Hoja de corte para el operador:** de qué barra sale cada pieza y para qué cliente.")
    st.dataframe(pd.DataFrame(hoja_de_corte(plan)), hide_index=True, width="stretch")
    col_informe, col_check = st.columns(2)
    with col_informe:
        st.markdown("**Cuentas del pedido** (informe económico)")
        st.dataframe(pd.DataFrame(tabla_informe(problema, plan)), hide_index=True, width="stretch",
                     column_config={"Importe (MXN)": st.column_config.NumberColumn(format="%.2f")})
    with col_check:
        st.markdown("**Revisión del plan**")
        mostrar_comprobaciones(problema, plan)
    with st.expander("Detalle por barra"):
        st.dataframe(pd.DataFrame(tabla_barras(plan)), hide_index=True, width="stretch")
    st.markdown("**Paso a paso de la máquina** (abre una barra para ver sus movimientos)")
    for barra_plan in plan.barras:
        with st.expander(f"Barra {barra_plan.id_barra} ({barra_plan.fuente.descripcion})"):
            for paso, texto in enumerate(operaciones(barra_plan), start=1):
                st.write(f"{paso}. {texto}")


# ------------------------------------------------------------------------ planes
with pestana_planes:
    if salida is None:
        st.info(SIN_RESULTADOS)
    else:
        problema, resultado, tres = salida["problema"], salida["resultado"], salida["tres"]
        recomendado, ffd = tres[0]["individuo"], salida["ffd"]
        valores_r, valores_f = triple_legible(recomendado.objetivos), triple_legible(ffd.objetivos)
        plan_r = recomendado.plan
        compradas = sum(b.fuente.origen == COMPRA for b in plan_r.barras)
        retazos = len(plan_r.barras) - compradas
        st.markdown(
            f'<div class="veredicto"><div class="titulo">Conviene la opción 1</div>Usa <b>{len(plan_r.barras)} '
            f'barras</b> ({compradas} compradas y {retazos} retazos guardados), gasta <b>${valores_r[0]:,.0f}</b> en '
            f'material, deja <b>{valores_r[1]} pedazos sobrantes</b> y la máquina trabaja <b>{duracion(valores_r[2])}</b>.'
            f'<br>{comparacion_en_palabras(valores_r, valores_f)}</div>', unsafe_allow_html=True)

        utilidad_r = informe_economico(problema, plan_r)["utilidad"] / 100
        utilidad_f = informe_economico(problema, ffd)["utilidad"] / 100
        def con_signo(valor: float, formato: str) -> str:
            return ("+" if valor > 0 else "-") + formato.format(abs(valor))

        def con_signo_tiempo(valor: float) -> str:
            return ("+" if valor > 0 else "-") + duracion(abs(valor))

        tarjetas = st.columns(5)
        for zona, etiqueta, actual, base, mostrar, cambio, inverso, ayuda in (
            (tarjetas[0], "Material", valores_r[0], valores_f[0], lambda v: f"${v:,.0f}",
             lambda d: con_signo(d, "${:,.0f}"), True,
             "Lo que cuestan las barras que hay que comprar (C). Los retazos guardados no cuestan."),
            (tarjetas[1], "Sobrantes", valores_r[1], valores_f[1], lambda v: f"{v}",
             lambda d: con_signo(d, "{:g}"), True, "Cuántos pedazos quedan sin usar al final (F)."),
            (tarjetas[2], "Tiempo de máquina", valores_r[2], valores_f[2], duracion,
             con_signo_tiempo, True, "Subir barras, cortar y cambiar la medida del tope (T)."),
            (tarjetas[3], "Ganancia", utilidad_r, utilidad_f, lambda v: f"${v:,.0f}",
             lambda d: con_signo(d, "${:,.0f}"), False, "Lo que se cobra menos material y máquina."),
            (tarjetas[4], "Calificación", recomendado.aptitud, aptitud(ffd.objetivos, resultado.referencias),
             lambda v: f"{v:.3f}", lambda d: con_signo(d, "{:.3f}"), False,
             "Aptitud A: junta costo, sobrantes y tiempo en un solo número. Más alto es mejor."),
        ):
            diferencia = actual - base
            zona.metric(etiqueta, mostrar(actual), help=ayuda,
                        delta=cambio(diferencia) if diferencia else "igual",
                        delta_color=("inverse" if inverso else "normal") if diferencia else "off",
                        delta_arrow="auto" if diferencia else "off")
        st.caption("Debajo de cada número está la diferencia contra la forma sencilla de cortar: primero las piezas "
                   "más largas, en la primera barra donde quepan (First Fit Decreasing). Verde quiere decir que el plan "
                   "del algoritmo sale mejor en ese punto.")

        st.subheader("Las tres opciones que encontró")
        st.caption("La opción 1 es la recomendada. Las otras dos son planes distintos que el algoritmo también "
                   "encontró, por si conviene otro equilibrio entre dinero, sobrantes y tiempo.")
        etiquetas_opcion = [f"Opción {n}" + (" · recomendada" if n == 1 else "") for n in range(1, len(tres) + 1)]
        for numero, (zona, elegido) in enumerate(zip(st.tabs(etiquetas_opcion), tres), start=1):
            with zona:
                plan = elegido["individuo"].plan
                if elegido["repetido"]:
                    st.warning("Esta opción repite el mismo plan físico de otra ya mostrada.")
                costo, sobrantes, tiempo = triple_legible(plan.objetivos)
                st.write(f"Material ${costo:,.0f} · {sobrantes} sobrantes · {duracion(tiempo)} de máquina · "
                         f"calificación {elegido['individuo'].aptitud:.3f}")
                mostrar_opcion(problema, plan, numero)

        with st.expander("Comparar las tres opciones lado a lado"):
            st.dataframe(pd.DataFrame([
                fila_resumen(f"Opción {n} (individuo {n})", el["individuo"].plan, el["individuo"].aptitud,
                             el["individuo"].rango, el["repetido"])
                for n, el in enumerate(tres, start=1)
            ]), hide_index=True, width="stretch")
            st.caption("Rango 1 significa que ningún otro plan de la población lo supera en los tres objetivos a la vez.")
            st.plotly_chart(figura_informe(
                [(f"Opción {n}", informe_economico(problema, el["individuo"].plan)) for n, el in enumerate(tres, start=1)]
                + [("Forma sencilla", informe_economico(problema, salida["ffd"]))]
            ), width="stretch", key="informe_general")
            st.plotly_chart(figura_desglose_tiempo(
                [(f"Opción {n}", el["individuo"].plan) for n, el in enumerate(tres, start=1)],
                problema.t_carga_ms, problema.t_corte_ms, problema.t_ajuste_ms,
            ), width="stretch", key="desglose")

        with st.expander("Datos técnicos de la ejecución"):
            a, b, c = st.columns(3)
            a.metric("Evaluaciones", resultado.evaluaciones)
            b.metric("Tiempo de cómputo", f"{resultado.tiempo_computo_s:.2f} s")
            c.metric("No dominados encontrados", len(resultado.frente_archivo))
            st.caption(
                f"{resultado.motivo_parada} Selección: "
                f"{'NSGA-II (dominancia)' if resultado.config.seleccion == DOMINANCIA else 'aptitud escalar'}. "
                f"Semilla {resultado.config.semilla}. Mutación por gen: {resultado.p_mutacion_usada:.4f} "
                f"({resultado.genes_mutados} genes mutados en total)."
            )

# ------------------------------------------------------------------ taller en vivo
with pestana_taller:
    if salida is None:
        st.info(SIN_RESULTADOS)
    else:
        problema, tres = salida["problema"], salida["tres"]
        opciones = {f"Opción {n}" + (" (recomendada)" if n == 1 else ""): el["individuo"].plan
                    for n, el in enumerate(tres, start=1)}
        opciones["Forma sencilla (FFD)"] = salida["ffd"]
        st.markdown('<div class="guia"><b>¿Qué hay aquí?</b> El plan visto como si estuvieras en la mesa de corte. '
                    'Elige qué quieres ver.</div>', unsafe_allow_html=True)
        modo_taller = st.radio(
            "Qué quieres ver",
            ["Cortar en 3D", "Carrera contra la forma sencilla", "Ver un plan cortándose"],
            horizontal=True, key="modo_taller", label_visibility="collapsed",
        )
        if modo_taller == "Cortar en 3D":
            st.markdown(
                "1. Mueve la **línea roja** sobre la barra de abajo (o escribe la medida). En la vista 3D se mueve igual.\n"
                "2. Presiona **«Aceptar corte»**: baja el disco, corta y la pieza se va a la fila de su cliente.\n"
                "3. ¿No quieres hacerlo a mano? Presiona **«Cortar todo el plan»** y mira cómo lo hace solo."
            )
            elegido_3d = st.selectbox("Plan a cortar", list(opciones), key="plan_3d")
            componentes.html(html_taller3d(datos_3d(problema, opciones[elegido_3d], elegido_3d)),
                             height=690, scrolling=False)
            st.caption("Los anillos de color sobre la barra marcan dónde corta el plan. El grosor del perfil está "
                       "exagerado para que se vea; los largos sí están a escala. Si cortas una medida que no está en el "
                       "plan, ese pedazo va al estante de sobrantes, y si no cabe por lo que se come el disco, no deja cortar.")
        else:
            if modo_taller.startswith("Carrera"):
                st.markdown("Los dos planes trabajan al mismo tiempo en dos mesas. Gana el que termina primero; "
                            "abajo se ve cuánto gastó y cuánto sobró cada uno.")
                carriles = [("Algoritmo genético (opción 1)", tres[0]["individuo"].plan),
                            ("Forma sencilla (FFD)", salida["ffd"])]
            else:
                st.markdown("Cada barra entra a la mesa, el tope se ajusta a la medida, el disco corta y la pieza cae "
                            "en la caja de su cliente. Lo que sobra va al estante gris.")
                elegido_taller = st.selectbox("Plan", list(opciones), key="plan_2d")
                carriles = [(elegido_taller, opciones[elegido_taller])]
            componentes.html(html_taller(datos_simulacion(problema, carriles)),
                             height=70 + 362 * len(carriles) + (60 if len(carriles) == 2 else 10), scrolling=False)
            st.caption("Barras grises lisas: compradas. Barras rayadas: retazos guardados. El reloj usa los mismos "
                       "tiempos de carga, corte y ajuste con los que se calcula el tiempo de máquina (T), así que la "
                       "animación dura exactamente lo que dice cada plan.")

# ------------------------------------------------------------------- paso a paso
if seccion == "Paso a paso":
    with contenedor_seccion:
        if salida is None:
            st.info(SIN_RESULTADOS)
        else:
            problema, resultado, tres = salida["problema"], salida["resultado"], salida["tres"]
            n = problema.n

            st.subheader("Del cromosoma al plan")
            st.write(
                "Un individuo es un vector de 4N números entre 0 y 1. El decodificador los lee siempre igual "
                "y arma el plan pieza por pieza. Elige un individuo y avanza con el control."
            )
            numero = st.radio("Individuo", list(range(1, len(tres) + 1)), horizontal=True,
                              format_func=lambda k: f"Individuo {k}")
            individuo = tres[numero - 1]["individuo"]
            traza = []
            plan_final = decodificar(problema, individuo.claves, traza)
            turno = {paso["pieza"].id_pieza: k for k, paso in enumerate(traza, start=1)}

            col_cromosoma, col_pasos = st.columns([2, 3])
            with col_cromosoma:
                st.markdown("**Cromosoma**")
                cromosoma = {"Pieza": [p.id_pieza for p in problema.piezas],
                             "Medida": [p.longitud_mm for p in problema.piezas]}
                for k, familia in enumerate(FAMILIAS):
                    cromosoma[familia] = individuo.claves[k * n:(k + 1) * n]
                cromosoma["Turno"] = [turno[p.id_pieza] for p in problema.piezas]
                st.dataframe(pd.DataFrame(cromosoma).style.format({f: "{:.3f}" for f in FAMILIAS}),
                             hide_index=True, width="stretch", height=min(35 * (n + 1) + 3, 460))
                st.caption("p = orden, a = barra, m = material, s = presentación. "
                           "El turno sale de ordenar las piezas por su clave p, de menor a mayor.")
            with col_pasos:
                paso_n = st.slider("Paso de la construcción", 1, n + 1, 1,
                                   help="El último paso es la secuencia física de corte dentro de cada barra.")
                if paso_n <= n:
                    paso = traza[paso_n - 1]
                    st.markdown(f"**Paso {paso_n} de {n + 1}**")
                    for linea in describir_paso(paso, problema.perdida_corte_mm):
                        st.write(linea)
                    st.plotly_chart(figura_construccion(paso["estado"], problema.perdida_corte_mm, paso["barra"]),
                                    width="stretch", key="construccion")
                else:
                    st.markdown(f"**Paso {n + 1} de {n + 1}: secuencia física de corte**")
                    st.write(
                        "Con las agrupaciones ya decididas, dentro de cada barra se cortan juntas las medidas iguales. "
                        "Así se hace el mínimo de ajustes y no hace falta que el algoritmo genético lo busque."
                    )
                    st.write(f"Resultado: {texto_objetivos(plan_final)}, aptitud {individuo.aptitud:.4f}.")
                    st.plotly_chart(figura_plan(plan_final, problema.perdida_corte_mm, problema.clientes),
                                    width="stretch", key="construccion_final")

            st.divider()
            st.subheader("Cruce y mutación en un ejemplo")
            if len(tres) < 2:
                st.info("Se necesitan al menos dos individuos para mostrar el cruce.")
            else:
                st.write(
                    "Se cruzan el individuo 1 (padre A) y el individuo 2 (padre B) con cruce uniforme: cada gen del "
                    "hijo viene de A o de B con probabilidad 0.5. Después, para que se vea el efecto, se muta un gen "
                    "al azar. El botón repite el ejemplo con otro sorteo."
                )
                if "sorteo_cruce" not in st.session_state:
                    st.session_state.sorteo_cruce = 0
                if st.button("Repetir con otro sorteo"):
                    st.session_state.sorteo_cruce += 1
                rng = random.Random(resultado.config.semilla * 1000 + st.session_state.sorteo_cruce)
                padre_a, padre_b = tres[0]["individuo"], tres[1]["individuo"]
                hijo, _ = cruce_uniforme(padre_a.claves, padre_b.claves, rng)
                gen_mutado = rng.randrange(4 * n)
                hijo[gen_mutado] = rng.random()
                plan_hijo = decodificar(problema, hijo)

                datos, origenes = {"Pieza": [p.id_pieza for p in problema.piezas]}, []
                for f, familia in enumerate(FAMILIAS):
                    datos[f"{familia} de A"] = padre_a.claves[f * n:(f + 1) * n]
                    datos[f"{familia} de B"] = padre_b.claves[f * n:(f + 1) * n]
                for f, familia in enumerate(FAMILIAS):
                    datos[f"{familia} del hijo"] = hijo[f * n:(f + 1) * n]
                for i in range(n):
                    letras = []
                    for f in range(4):
                        g = f * n + i
                        if g == gen_mutado:
                            letras.append("M")
                        elif hijo[g] == padre_a.claves[g]:
                            letras.append("A")
                        else:
                            letras.append("B")
                    origenes.append(letras)
                datos["Origen (p, a, m, s)"] = [", ".join(letras) for letras in origenes]
                tabla_cruce = pd.DataFrame(datos)

                def colorear(df):
                    estilos = pd.DataFrame("", index=df.index, columns=df.columns)
                    fondo = {"A": "#cde2fb", "B": "#fbd9cc", "M": "#ffe08a"}
                    for i in range(n):
                        for f, familia in enumerate(FAMILIAS):
                            estilos.loc[i, f"{familia} del hijo"] = f"background-color: {fondo[origenes[i][f]]}; color: #0b0b0b"
                    return estilos

                numericas = [c for c in tabla_cruce.columns if c not in ("Pieza", "Origen (p, a, m, s)")]
                st.dataframe(tabla_cruce.style.apply(colorear, axis=None).format({c: "{:.3f}" for c in numericas}),
                             hide_index=True, width="stretch", height=min(35 * (n + 1) + 3, 460))
                st.caption("En las columnas del hijo: azul = gen heredado de A, naranja = heredado de B, "
                           "amarillo (M) = gen mutado. La última columna dice lo mismo con letras.")

                def barras_de(plan):
                    return {(b.fuente.id, tuple(sorted(p.longitud_mm for p in b.piezas))) for b in plan.barras}

                heredadas = barras_de(plan_hijo) & (barras_de(padre_a.plan) | barras_de(padre_b.plan))
                if firma_fisica(plan_hijo) == firma_fisica(padre_a.plan):
                    parecido = "El hijo resultó con el mismo plan físico que el padre A."
                elif firma_fisica(plan_hijo) == firma_fisica(padre_b.plan):
                    parecido = "El hijo resultó con el mismo plan físico que el padre B."
                else:
                    parecido = (f"El hijo es un plan distinto a los dos padres. {len(heredadas)} de sus "
                                f"{len(barras_de(plan_hijo))} barras distintas ya existían en alguno de ellos.")
                st.write(parecido)
                barra_mas_larga = max(f.longitud_mm for f in problema.fuentes)
                for zona, (titulo, plan) in zip(st.columns(3), (
                    ("Padre A", padre_a.plan), ("Padre B", padre_b.plan), ("Hijo", plan_hijo),
                )):
                    with zona:
                        st.markdown(f"**{titulo}**: {texto_objetivos(plan)}, "
                                    f"A = {aptitud(plan.objetivos, resultado.referencias):.4f}")
                        st.plotly_chart(figura_plan(plan, problema.perdida_corte_mm, problema.clientes, barra_mas_larga,
                                                    compacta=True), width="stretch", key=f"cruce_{titulo}")

# --------------------------------------------------------------------- evolución
if seccion == "Evolución":
    with contenedor_seccion:
        if salida is None:
            st.info(SIN_RESULTADOS)
        else:
            resultado, problema = salida["resultado"], salida["problema"]
            st.subheader("Evolución de la aptitud")
            inicial, final = resultado.historial[0], resultado.historial[-1]
            a1, a2, a3 = st.columns(3)
            a1.metric("Mejor aptitud, generación 0", f"{inicial['A_max']:.4f}")
            a2.metric(f"Mejor aptitud, generación {final['generacion']}", f"{final['A_max']:.4f}",
                      delta=f"{(final['A_max'] / inicial['A_max'] - 1) * 100:+.1f} %")
            a3.metric("Aptitud del plan FFD", f"{aptitud(salida['ffd'].objetivos, resultado.referencias):.4f}")
            st.plotly_chart(figura_evolucion(resultado.historial, "A"), width="stretch", key="evolucion_A")
            st.caption("La línea del máximo nunca baja porque el mejor plan siempre sobrevive. El promedio sube y baja "
                       "porque cada generación entran hijos nuevos.")

            st.subheader("Evolución de cada objetivo")
            st.write("Mínimo y promedio de cada objetivo en la población. Los tres mínimos pueden pertenecer "
                     "a individuos distintos.")
            for columna, objetivo in zip(st.columns(3), "CFT"):
                columna.plotly_chart(figura_evolucion(resultado.historial, objetivo), width="stretch",
                                     key=f"evolucion_{objetivo}")

            st.subheader("La población generación por generación")
            st.write(
                "Cada punto agrupa a los individuos con los mismos valores; entre más individuos, más grande. "
                "Al reproducir se ve cómo la población deja las zonas caras y lentas y se junta en el primer frente."
            )
            ejes = st.radio("Objetivos a comparar", ["C y T", "C y F", "F y T"], horizontal=True)
            st.plotly_chart(figura_animacion(resultado.instantaneas, ejes[0], ejes[-1]), width="stretch",
                            key="animacion")

            st.subheader("El mejor plan de cada generación")
            total_generaciones = len(resultado.planes_destacados) - 1
            generacion_vista = st.slider("Generación", 0, total_generaciones, 0) if total_generaciones else 0
            plan_visto = resultado.planes_destacados[generacion_vista]
            plan_inicial = resultado.planes_destacados[0]
            actual, base = triple_legible(plan_visto.objetivos), triple_legible(plan_inicial.objetivos)
            columnas = st.columns(4)
            aptitud_vista = aptitud(plan_visto.objetivos, resultado.referencias)
            aptitud_base = aptitud(plan_inicial.objetivos, resultado.referencias)
            columnas[0].metric("Aptitud A", f"{aptitud_vista:.4f}",
                               delta=f"{aptitud_vista - aptitud_base:+.4f} contra la generación 0" if aptitud_vista != aptitud_base else None)
            for zona, etiqueta, k, formato in zip(
                columnas[1:], ("Costo C (MXN)", "Sobrantes F (tramos)", "Tiempo T (s)"), range(3), ("{:,.2f}", "{}", "{:g}"),
            ):
                cambio = actual[k] - base[k]
                zona.metric(etiqueta, formato.format(actual[k]),
                            delta=f"{cambio:g} contra la generación 0" if cambio else None, delta_color="inverse")
            st.caption("Es el plan de mayor aptitud de la población en esa generación.")
            st.plotly_chart(figura_plan(plan_visto, problema.perdida_corte_mm, problema.clientes), width="stretch",
                            key="plan_por_generacion")

            st.subheader("Planes no dominados de la población final")
            finales = sorted({ind.objetivos for ind in resultado.poblacion if ind.rango == 1})
            legibles = [triple_legible(t) for t in finales]
            for columna, (x, y) in zip(st.columns(3), (("C", "F"), ("C", "T"), ("F", "T"))):
                columna.plotly_chart(figura_dispersion(legibles, x, y), width="stretch", key=f"disp_{x}{y}")
            st.dataframe(tabla_triples(finales, resultado.referencias), hide_index=True)

# ------------------------------------------------------------------- comparación
if seccion == "Comparación":
    with contenedor_seccion:
        if salida is None:
            st.info(SIN_RESULTADOS)
        else:
            datos = comparacion_como_dict(salida)
            resultado, problema = salida["resultado"], salida["problema"]
            st.write(
                "Todos los métodos usan el mismo pedido, las mismas reglas de corte y las mismas fórmulas. "
                "Para el algoritmo genético y la búsqueda aleatoria se toman los no dominados entre todas "
                "sus evaluaciones."
            )
            izquierda, derecha = st.columns(2)
            with izquierda:
                st.subheader("Algoritmo genético")
                st.dataframe(tabla_triples(resultado.frente_archivo, resultado.referencias), hide_index=True)
                st.subheader("First Fit Decreasing")
                st.dataframe(pd.DataFrame([fila_resumen("FFD", salida["ffd"],
                                                        aptitud(salida["ffd"].objetivos, resultado.referencias))]),
                             hide_index=True)
                if datos["ffd_dominado_por_ag"]:
                    st.write("El algoritmo genético encontró al menos un plan que supera al de FFD en los tres objetivos.")
                elif datos["ffd_presente_en_ag"]:
                    st.write("El algoritmo genético encontró el mismo resultado que FFD (empate).")
                elif datos["ag_dominado_por_ffd"]:
                    st.write(f"FFD supera a {datos['ag_dominado_por_ffd']:.0%} de los planes del algoritmo genético.")
                else:
                    st.write("Ni FFD ni el algoritmo genético se superan: ofrecen compromisos distintos.")
            with derecha:
                if salida["aleatoria"]:
                    st.subheader("Búsqueda aleatoria")
                    st.dataframe(tabla_triples(salida["aleatoria"]["frente"], resultado.referencias), hide_index=True)
                    st.write(
                        f"El algoritmo genético supera a {datos['cobertura_ag_sobre_aleatoria']:.0%} de los planes de "
                        f"la búsqueda aleatoria, y esta supera a {datos['cobertura_aleatoria_sobre_ag']:.0%} de los "
                        f"del algoritmo genético. Coinciden en {datos['coincidencias_ag_aleatoria']}."
                    )
                if salida["exacto"] is not None:
                    st.subheader("Frente exacto")
                    st.dataframe(tabla_triples(salida["exacto"], resultado.referencias), hide_index=True)
                    st.write("El algoritmo genético recuperó "
                             f"{datos['fraccion_del_exacto_recuperada_por_ag']:.0%} del frente exacto.")
                elif con_exacto:
                    st.info(f"El frente exacto solo se calcula para pedidos de hasta {MAX_PIEZAS_EXACTO} piezas.")

            st.divider()
            st.subheader("Lado a lado: algoritmo genético y First Fit Decreasing")
            tres = salida["tres"]
            elegido = st.selectbox("Plan del algoritmo genético", list(range(1, len(tres) + 1)),
                                   format_func=lambda k: f"Individuo {k}")
            plan_ag, plan_ffd = tres[elegido - 1]["individuo"].plan, salida["ffd"]
            valores_ag, valores_ffd = triple_legible(plan_ag.objetivos), triple_legible(plan_ffd.objetivos)
            barra_mas_larga = max(f.longitud_mm for f in problema.fuentes)
            col_ag, col_ffd = st.columns(2)
            with col_ag:
                st.markdown(f"**Individuo {elegido} del algoritmo genético**")
                for zona, etiqueta, k, formato in zip(
                    st.columns(3), ("Costo (MXN)", "Sobrantes", "Tiempo (s)"), range(3), ("{:,.2f}", "{}", "{:g}"),
                ):
                    diferencia = valores_ag[k] - valores_ffd[k]
                    zona.metric(etiqueta, formato.format(valores_ag[k]),
                                delta=f"{diferencia:g} contra FFD" if diferencia else None, delta_color="inverse")
                st.plotly_chart(figura_plan(plan_ag, problema.perdida_corte_mm, problema.clientes, barra_mas_larga,
                                            compacta=True), width="stretch", key="lado_ag")
            with col_ffd:
                st.markdown("**First Fit Decreasing**")
                for zona, etiqueta, k, formato in zip(
                    st.columns(3), ("Costo (MXN)", "Sobrantes", "Tiempo (s)"), range(3), ("{:,.2f}", "{}", "{:g}"),
                ):
                    zona.metric(etiqueta, formato.format(valores_ffd[k]))
                st.plotly_chart(figura_plan(plan_ffd, problema.perdida_corte_mm, problema.clientes, barra_mas_larga,
                                            compacta=True), width="stretch", key="lado_ffd")
            st.caption("FFD ordena las piezas de mayor a menor, mete cada una en la primera barra compatible donde cabe y, "
                       "si abre una barra, toma la más barata (primero los retazos). Verde en la diferencia significa que "
                       "el algoritmo genético es mejor en ese objetivo.")

# ------------------------------------------------------------------ casos límite
if seccion == "Casos límite":
    with contenedor_seccion:
        st.write(
            "Situaciones poco comunes que el sistema debe resolver bien. Cada caso se ejecuta de verdad: se valida "
            "la entrada, corre el algoritmo genético y, donde aplica, se compara con el frente exacto. Los casos "
            "sencillos usan barras de 4000 mm a $400 y de 6000 mm a $600; los de calidad e inventario traen sus "
            "propios datos."
        )
        if st.button("Ejecutar los casos límite"):
            st.session_state.casos = ejecutar_casos()
        casos = st.session_state.get("casos")
        if casos:
            aprobados = sum(c["correcto"] for c in casos)
            st.metric("Casos correctos", f"{aprobados} de {len(casos)}")
            st.dataframe(pd.DataFrame([{
                "Caso": c["nombre"],
                "Qué se prueba": c["prueba"],
                "Esperado": c["esperado"],
                "Obtenido": c["obtenido"],
                "Resultado": "Correcto" if c["correcto"] else "FALLA",
            } for c in casos]), hide_index=True, width="stretch")
            nombre_caso = st.selectbox("Ver un caso con detalle", [c["nombre"] for c in casos])
            caso = next(c for c in casos if c["nombre"] == nombre_caso)
            st.write(caso["prueba"])
            st.write(f"Esperado: {caso['esperado']}.")
            st.write(f"Obtenido: {caso['obtenido']}.")
            if caso["plan"] is not None:
                st.plotly_chart(figura_plan(caso["plan"], caso["problema"].perdida_corte_mm, caso["problema"].clientes),
                                width="stretch", key="plan_caso")
                st.dataframe(pd.DataFrame(hoja_de_corte(caso["plan"])), hide_index=True, width="stretch")

# ------------------------------------------------------------------- rendimiento
if seccion == "Rendimiento":
    with contenedor_seccion:
        st.write(
            "Tres casos principales muestran que el sistema da buenos resultados, y siete casos de respaldo los "
            "justifican desde otro ángulo: otras semillas, comparación contra probar al azar, otras condiciones del "
            "pedido. Así el buen resultado no depende de una sola corrida. Todos se ejecutan en el momento con semillas "
            "fijas y la configuración por defecto (50 planes, 200 rondas); tardan alrededor de un minuto."
        )
        if st.button("Ejecutar los casos de rendimiento"):
            barra = st.progress(0.0, text="Ejecutando casos...")
            st.session_state.rendimiento = ejecutar_rendimiento(
                al_avanzar=lambda k, total: barra.progress(k / total, text=f"Caso {k} de {total}")
            )
            barra.empty()
        rendimiento = st.session_state.get("rendimiento")
        if rendimiento:
            st.metric("Casos cumplidos", f"{sum(c['correcto'] for c in rendimiento)} de {len(rendimiento)}")
            principales = [c for c in rendimiento if c["tipo"] == "Principal"]
            respaldo = [c for c in rendimiento if c["tipo"] == "Respaldo"]

            st.subheader("Casos principales")
            for caso in principales:
                with st.container(border=True):
                    st.markdown(f"**{caso['id']}. {caso['nombre']}**: {'cumple' if caso['correcto'] else 'NO CUMPLE'}")
                    st.write(caso["demuestra"])
                    st.write(f"Se espera: {caso['esperado']}.")
                    st.write(f"Resultado: {caso['obtenido']}.")
                    apoyos = [r for r in respaldo if r["respalda"] == caso["id"]]
                    st.caption("Lo respaldan: " + "; ".join(f"{r['id']} {r['nombre']}" for r in apoyos))
                    if caso.get("barras"):
                        st.plotly_chart(figura_barras(caso["barras"], "Algoritmo genético contra el método sencillo"),
                                        width="stretch", key=f"rend_{caso['id']}")
                    if caso.get("planes"):
                        problema_caso, plan_ag, plan_ffd = caso["planes"]
                        largo = max(f.longitud_mm for f in problema_caso.fuentes)
                        col_ag, col_ffd = st.columns(2)
                        with col_ag:
                            st.markdown("**Plan del algoritmo genético**")
                            st.plotly_chart(figura_plan(plan_ag, problema_caso.perdida_corte_mm, problema_caso.clientes,
                                                        largo, compacta=True), width="stretch", key="rend_plan_ag")
                        with col_ffd:
                            st.markdown("**Plan del método sencillo (FFD)**")
                            st.plotly_chart(figura_plan(plan_ffd, problema_caso.perdida_corte_mm, problema_caso.clientes,
                                                        largo, compacta=True), width="stretch", key="rend_plan_ffd")
                    if caso.get("frentes"):
                        for zona, (titulo, frente) in zip(st.columns(2), caso["frentes"].items()):
                            with zona:
                                st.markdown(f"**{titulo}**")
                                st.dataframe(tabla_triples(frente), hide_index=True, width="stretch")

            st.subheader("Casos de respaldo")
            for fila in range(0, len(respaldo), 2):
                for zona, caso in zip(st.columns(2), respaldo[fila:fila + 2]):
                    with zona, st.container(border=True):
                        st.markdown(f"**{caso['id']}. {caso['nombre']}** (respalda a {caso['respalda']}): "
                                    f"{'cumple' if caso['correcto'] else 'NO CUMPLE'}")
                        st.write(caso["demuestra"])
                        st.write(f"Se espera: {caso['esperado']}.")
                        st.write(f"Resultado: {caso['obtenido']}.")
                        if caso.get("barras"):
                            st.plotly_chart(figura_barras(caso["barras"], ""), width="stretch",
                                            key=f"rend_{caso['id']}")

# ---------------------------------------------------------------------- exportar
with pestana_exportar:
    if salida is not None:
        st.divider()
        st.subheader("Descargar resultados")
        completo = exportar_json(salida["problema"], salida["resultado"], salida["tres"], comparacion_como_dict(salida))
        st.download_button(
            "Descargar ejecución completa (JSON)",
            json.dumps(completo, ensure_ascii=False, indent=2),
            file_name="cortegen_ejecucion.json", mime="application/json",
        )
        st.download_button(
            "Descargar hoja de corte (CSV)", csv_hoja_de_corte(salida["tres"]),
            file_name="cortegen_hoja_de_corte.csv", mime="text/csv",
        )
        st.download_button(
            "Descargar tabla de resultados e informe (CSV)", csv_resultados(salida["problema"], salida["tres"]),
            file_name="cortegen_resultados.csv", mime="text/csv",
        )
