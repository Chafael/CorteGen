"""Interfaz de CorteGen. Se abre con:  streamlit run app.py

La app es un recorrido de cuatro pasos (Datos, Calcular, Resultados, Taller) más una página para el maestro con el
modelo explicado en corto. Todo el cálculo vive en el paquete cortegen; aquí solo se muestra.
"""
import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as componentes

from cortegen import __version__
from cortegen.aptitud import aptitud, rangos, referencias_aptitud
from cortegen.graficas import figura_barras, figura_desglose_tiempo, figura_evolucion, figura_informe, figura_plan
from cortegen.modelo import COMPRA, ErrorDeValidacion, crear_problema
from cortegen.nsga2 import ConfigAG, ejecutar_ag
from cortegen.pedidos import cargar_datos, generar_pedido
from cortegen.plan import informe_economico, operaciones, verificar_plan
from cortegen.referencias import first_fit_decreasing
from cortegen.rendimiento import ejecutar_casos as ejecutar_rendimiento
from cortegen.resultados import (
    csv_hoja_de_corte, csv_resultados, exportar_json, fila_resumen, hoja_de_corte,
    seleccionar_tres, tabla_barras, tabla_informe, triple_legible,
)
from cortegen.taller import datos_simulacion, html_taller
from cortegen.taller3d import datos_3d, html_taller3d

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


# ----------------------------------------------------------------------- portada
st.markdown("""
<div class="portada">
  <h1>CorteGen</h1>
  <p>Te dice cómo cortar las barras de aluminio para surtir los pedidos de tus clientes gastando menos material,
  dejando menos sobrantes y usando menos tiempo de máquina.</p>
  <div class="pasos"><span><b>1</b>Llena los datos</span><span><b>2</b>Calcula</span>
  <span><b>3</b>Mira los resultados</span><span><b>4</b>Míralo en el taller</span></div>
</div>
""", unsafe_allow_html=True)

paso_datos, paso_calcular, paso_resultados, paso_taller, paso_maestro = st.tabs(
    ["1 · Datos", "2 · Calcular", "3 · Resultados", "4 · Taller", "Para el maestro"]
)
SIN_RESULTADOS = "Todavía no hay resultados. Ve al paso «2 · Calcular» y presiona «Calcular el mejor plan»."


def guia(html: str) -> None:
    st.markdown(f'<div class="guia">{html}</div>', unsafe_allow_html=True)


def duracion(segundos: float) -> str:
    """9 min 20 s en lugar de 560 s."""
    minutos, resto = divmod(round(segundos), 60)
    return f"{minutos} min {resto} s" if minutos else f"{resto} s"


# ===================================================================== 1 · DATOS
with paso_datos:
    guia("<b>Aquí se llenan los datos.</b> Son tres partes: lo que piden los clientes, lo que tiene el taller y "
         "cómo trabaja la máquina. Ya vienen llenas con un ejemplo, así que puedes pasar directo al paso 2 o cambiar "
         "cualquier número dando clic en la tabla.")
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

    # ---- A. pedido
    st.subheader("A. ¿Qué piden los clientes?")
    st.caption("Cada renglón es una medida que pide un cliente: de qué tipo de perfil, cuántas piezas, la calidad "
               "mínima de aluminio que acepta y a cuánto se la vendes.")
    pedido_editado = st.data_editor(
        st.session_state.tablas["pedido"], num_rows="dynamic", width="stretch", key=f"pedido_{version}",
        column_config={
            "cliente": st.column_config.TextColumn("Cliente"),
            "perfil": st.column_config.TextColumn("Tipo de perfil"),
            "longitud_mm": st.column_config.NumberColumn("Medida (mm)", min_value=1, step=1),
            "cantidad": st.column_config.NumberColumn("Cuántas piezas", min_value=1, step=1),
            "aleacion_minima": st.column_config.TextColumn("Calidad mínima"),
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
        semilla_pedido = g4.number_input("Semilla del pedido", min_value=0, value=7, step=1,
                                         help="Con la misma semilla sale el mismo pedido.")
        pedir_aleatorio = st.button("Generar pedido")

    # ---- B. taller (base de conocimiento)
    st.subheader("B. ¿Qué tiene el taller?")
    st.caption("Esta es la base de conocimiento: lo que el programa sabe del taller para decidir de dónde sale cada pieza.")
    col_compra, col_retazo = st.columns(2)
    with col_compra:
        st.markdown("**Barras que se pueden comprar**")
        st.caption("Barras nuevas de la tienda, con su largo y precio. Se compran las que hagan falta.")
        catalogo_editado = st.data_editor(
            st.session_state.tablas["catalogo"], num_rows="dynamic", width="stretch", key=f"catalogo_{version}",
            column_config={
                "id": st.column_config.TextColumn("Clave"),
                "perfil": st.column_config.TextColumn("Tipo de perfil"),
                "aleacion": st.column_config.TextColumn("Calidad"),
                "longitud_mm": st.column_config.NumberColumn("Largo (mm)", min_value=1, step=1),
                "precio_mxn": st.column_config.NumberColumn("Precio (MXN)", min_value=0.01, format="%.2f"),
            },
        )
    with col_retazo:
        st.markdown("**Pedazos guardados (retazos)**")
        st.caption("Sobrantes de trabajos anteriores. Ya están pagados, así que no cuestan, pero hay pocos.")
        inventario_editado = st.data_editor(
            st.session_state.tablas["inventario"], num_rows="dynamic", width="stretch", key=f"inventario_{version}",
            column_config={
                "id": st.column_config.TextColumn("Clave"),
                "perfil": st.column_config.TextColumn("Tipo de perfil"),
                "aleacion": st.column_config.TextColumn("Calidad"),
                "longitud_mm": st.column_config.NumberColumn("Largo (mm)", min_value=1, step=1),
                "cantidad": st.column_config.NumberColumn("Cuántos hay", min_value=0, step=1),
            },
        )
    st.markdown("**Calidades de aluminio**")
    st.caption("Mientras más alto el nivel, mejor el aluminio. Una pieza puede salir de la calidad que pidió el cliente "
               "o de una mejor, nunca de una peor.")
    materiales_editados = st.data_editor(
        st.session_state.tablas["materiales"], num_rows="dynamic", key=f"materiales_{version}",
        column_config={
            "aleacion": st.column_config.TextColumn("Calidad (aleación)"),
            "nivel": st.column_config.NumberColumn("Nivel", min_value=1, step=1, help="Mayor número, mejor material."),
        },
    )

    # ---- C. máquina
    st.subheader("C. ¿Cómo trabaja la máquina de corte?")
    st.caption("Con estos datos se calcula el tiempo de cada plan y cuánto cuesta usar la máquina.")
    m1, m2, m3, m4, m5 = st.columns(5)
    perdida = m1.number_input("Lo que se come el disco (mm)", min_value=0,
                              value=PARAMETROS["perdida_por_corte_mm"], step=1,
                              help="Cada corte desperdicia este grosor de aluminio.")
    t_carga = m2.number_input("Subir una barra (s)", min_value=0.0, value=float(PARAMETROS["tiempo_carga_s"]),
                              step=1.0)
    t_corte = m3.number_input("Hacer un corte (s)", min_value=0.0, value=float(PARAMETROS["tiempo_corte_s"]),
                              step=1.0)
    t_ajuste = m4.number_input("Cambiar la medida (s)", min_value=0.0, value=float(PARAMETROS["tiempo_ajuste_s"]),
                               step=1.0, help="Mover el tope cuando la siguiente pieza tiene otra medida.")
    tarifa = m5.number_input("Costo de la máquina (MXN/h)", min_value=0.0,
                             value=float(PARAMETROS["tarifa_maquina_mxn_h"]), step=10.0)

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

    st.success("Cuando tengas los datos listos, pasa a la pestaña «2 · Calcular».")


def armar_problema():
    return crear_problema(
        filas_de(materiales_editados), filas_de(catalogo_editado), filas_de(inventario_editado),
        filas_de(pedido_editado), perdida, t_carga, t_corte, t_ajuste, tarifa,
    )


# ================================================================== 2 · CALCULAR
with paso_calcular:
    guia("<b>¿Qué hace el programa?</b> Hay muchísimas formas de repartir las piezas en las barras y no se pueden "
         "revisar todas. Por eso usa un <b>algoritmo genético</b>: arma 50 planes al azar, se queda con los mejores, "
         "los combina y les hace pequeños cambios, como en la selección natural. Lo repite 200 veces y cada vez los "
         "planes salen mejores.")
    st.markdown("**Para cada pieza del pedido, el programa decide:**")
    st.markdown(
        "- **En qué barra va**, junto con qué otras piezas.\n"
        "- **De qué calidad de aluminio sale**: la que pidió el cliente o una mejor si conviene.\n"
        "- **De dónde sale la barra**: si se compra nueva (y de qué largo) o si se usa un retazo guardado.\n"
        "- **En qué orden se corta**, para cambiar la medida de la máquina lo menos posible."
    )
    st.markdown("**Y busca que el plan tenga:** poco **dinero en material**, pocos **pedazos sobrantes** y poco "
                "**tiempo de máquina**.")

    with st.expander("Ajustes del algoritmo (opcional)"):
        st.caption("No hace falta cambiarlos. Son los valores de la propuesta.")
        a1, a2, a3, a4 = st.columns(4)
        poblacion = a1.number_input("Planes por ronda (población)", min_value=3, value=50, step=1)
        generaciones = a2.number_input("Rondas (generaciones)", min_value=0, value=200, step=10)
        p_cruce = a3.slider("Probabilidad de combinar dos planes (cruce)", 0.0, 1.0, 0.8, 0.05)
        semilla = a4.number_input("Semilla", min_value=0, value=42, step=1,
                                  help="Con la misma semilla sale el mismo resultado; sirve para repetir la prueba.")
        mutacion_auto = st.checkbox("Mutación automática: en promedio un cambio pequeño por plan nuevo", value=True)
        p_mutacion = None
        if not mutacion_auto:
            p_mutacion = st.slider("Probabilidad de mutación por gen", 0.0, 1.0, 0.01, 0.005, format="%.3f")

    ejecutar = st.button("Calcular el mejor plan", type="primary", width="stretch")

    if ejecutar:
        try:
            problema = armar_problema()
            config = ConfigAG(int(poblacion), int(generaciones), float(p_cruce), p_mutacion, int(semilla))
            config.validar()
        except ErrorDeValidacion as error:
            st.session_state.salida = None
            st.error("Hay datos que revisar en el paso 1:")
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
            st.session_state.salida = {
                "problema": problema, "resultado": resultado,
                "tres": seleccionar_tres(resultado.poblacion), "ffd": first_fit_decreasing(problema),
            }

    salida = st.session_state.salida
    if salida is not None:
        resultado = salida["resultado"]
        st.success(f"Listo: se probaron {resultado.evaluaciones:,} planes en {resultado.tiempo_computo_s:.1f} s. "
                   "Abre la pestaña «3 · Resultados».")
        st.subheader("Cómo fue mejorando")
        st.caption("Cada punto es una ronda. La línea azul es la calificación del mejor plan de esa ronda y la naranja el "
                   "promedio de los 50. Que suban quiere decir que el algoritmo va aprendiendo.")
        st.plotly_chart(figura_evolucion(resultado.historial, "A"), width="stretch", key="evo_A")
        with st.expander("Ver cómo bajaron el dinero, los sobrantes y el tiempo"):
            for objetivo in ("C", "F", "T"):
                st.plotly_chart(figura_evolucion(resultado.historial, objetivo), width="stretch", key=f"evo_{objetivo}")

salida = st.session_state.salida


# ================================================================= 3 · RESULTADOS
def comparacion_en_palabras(r, f) -> str:
    """Diferencias del plan recomendado contra la forma sencilla, dichas como en el taller."""
    def plural(n, palabra):
        return f"{n} {palabra}{'s' if n > 1 else ''}"
    partes = []
    if r[0] != f[0]:
        partes.append(f"ahorra ${f[0] - r[0]:,.0f} en material" if r[0] < f[0] else f"gasta ${r[0] - f[0]:,.0f} más en material")
    if r[1] != f[1]:
        partes.append(f"deja {plural(f[1] - r[1], 'sobrante')} menos" if r[1] < f[1] else f"deja {plural(r[1] - f[1], 'sobrante')} más")
    if r[2] != f[2]:
        partes.append(f"termina {duracion(f[2] - r[2])} antes" if r[2] < f[2] else f"tarda {duracion(r[2] - f[2])} más")
    if not partes:
        return "Sale igual que la forma sencilla de cortar: en este pedido no había nada que mejorar."
    texto = ", ".join(partes[:-1]) + (" y " if len(partes) > 1 else "") + partes[-1]
    return f"Comparado con la forma sencilla de cortar, {texto}."


def mostrar_revision(problema, plan) -> None:
    chequeo = verificar_plan(problema, plan)
    for clave, texto in (
        ("cantidades_ok", "Salen exactamente las piezas del pedido"),
        ("compatibilidad_ok", "Cada pieza sale de su perfil y de su calidad o una mejor"),
        ("existencias_ok", "No se usan más retazos de los que hay"),
        ("capacidad_ok", "Ninguna barra se pasa de su largo"),
        ("balance_por_barra_ok", "Las medidas cuadran en cada barra"),
        ("balance_global_ok", "Las medidas cuadran en total"),
    ):
        st.write(("Sí: " if chequeo[clave] else "ERROR: ") + texto)
    st.caption(f"{chequeo['material_total_mm']} mm de barras = {chequeo['material_piezas_mm']} en piezas + "
               f"{chequeo['perdida_cortes_mm']} que se come el disco + {chequeo['sobrante_total_mm']} de sobrantes.")


def mostrar_opcion(problema, plan, numero: int) -> None:
    st.markdown("**Así se cortan las barras.** Cada fila es una barra; cada color es un cliente; lo gris del final "
                "es lo que sobra y las barras rayadas son retazos guardados.")
    st.plotly_chart(figura_plan(plan, problema.perdida_corte_mm, problema.clientes), width="stretch",
                    key=f"plan_{numero}")
    st.markdown("**Hoja de corte para el operador:** de qué barra sale cada pieza y para qué cliente.")
    st.dataframe(pd.DataFrame(hoja_de_corte(plan)), hide_index=True, width="stretch")
    col_informe, col_revision = st.columns(2)
    with col_informe:
        st.markdown("**Cuentas del pedido** (informe económico)")
        st.dataframe(pd.DataFrame(tabla_informe(problema, plan)), hide_index=True, width="stretch",
                     column_config={"Importe (MXN)": st.column_config.NumberColumn(format="%.2f")})
    with col_revision:
        st.markdown("**Revisión del plan**")
        mostrar_revision(problema, plan)
    with st.expander("Detalle por barra"):
        st.dataframe(pd.DataFrame(tabla_barras(plan)), hide_index=True, width="stretch")
    with st.expander("Movimientos de la máquina, barra por barra"):
        for barra_plan in plan.barras:
            st.markdown(f"**Barra {barra_plan.id_barra}** ({barra_plan.fuente.descripcion})")
            st.markdown("\n".join(f"{paso}. {texto}" for paso, texto in enumerate(operaciones(barra_plan), start=1)))


with paso_resultados:
    if salida is None:
        st.info(SIN_RESULTADOS)
    else:
        problema, resultado, tres = salida["problema"], salida["resultado"], salida["tres"]
        recomendado, ffd = tres[0]["individuo"], salida["ffd"]
        valores_r, valores_f = triple_legible(recomendado.objetivos), triple_legible(ffd.objetivos)
        plan_r = recomendado.plan
        compradas = sum(b.fuente.origen == COMPRA for b in plan_r.barras)
        st.markdown(
            f'<div class="veredicto"><div class="titulo">Conviene la opción 1</div>Usa <b>{len(plan_r.barras)} '
            f'barras</b> ({compradas} compradas y {len(plan_r.barras) - compradas} retazos guardados), gasta '
            f'<b>${valores_r[0]:,.0f}</b> en material, deja <b>{valores_r[1]} pedazos sobrantes</b> y la máquina '
            f'trabaja <b>{duracion(valores_r[2])}</b>.<br>{comparacion_en_palabras(valores_r, valores_f)}</div>',
            unsafe_allow_html=True)

        def con_signo(valor: float, formato: str) -> str:
            return ("+" if valor > 0 else "-") + formato.format(abs(valor))

        utilidad_r = informe_economico(problema, plan_r)["utilidad"] / 100
        utilidad_f = informe_economico(problema, ffd)["utilidad"] / 100
        tarjetas = st.columns(5)
        for zona, etiqueta, actual, base, mostrar, cambio, inverso, ayuda in (
            (tarjetas[0], "Material", valores_r[0], valores_f[0], lambda v: f"${v:,.0f}",
             lambda d: con_signo(d, "${:,.0f}"), True, "Lo que cuestan las barras que hay que comprar."),
            (tarjetas[1], "Sobrantes", valores_r[1], valores_f[1], str,
             lambda d: con_signo(d, "{:g}"), True, "Cuántos pedazos quedan sin usar al final."),
            (tarjetas[2], "Tiempo de máquina", valores_r[2], valores_f[2], duracion,
             lambda d: ("+" if d > 0 else "-") + duracion(abs(d)), True, "Subir barras, cortar y cambiar la medida."),
            (tarjetas[3], "Ganancia", utilidad_r, utilidad_f, lambda v: f"${v:,.0f}",
             lambda d: con_signo(d, "${:,.0f}"), False, "Lo que se cobra menos material y máquina."),
            (tarjetas[4], "Calificación", recomendado.aptitud, aptitud(ffd.objetivos, resultado.referencias),
             lambda v: f"{v:.3f}", lambda d: con_signo(d, "{:.3f}"), False,
             "Junta dinero, sobrantes y tiempo en un solo número. Más alto es mejor."),
        ):
            diferencia = actual - base
            zona.metric(etiqueta, mostrar(actual), help=ayuda,
                        delta=cambio(diferencia) if diferencia else "igual",
                        delta_color=("inverse" if inverso else "normal") if diferencia else "off",
                        delta_arrow="auto" if diferencia else "off")
        st.caption("Debajo de cada número está la diferencia contra la forma sencilla de cortar (primero las piezas más "
                   "largas, en la primera barra donde quepan). Verde quiere decir que el plan del algoritmo sale mejor.")

        st.subheader("Las tres opciones que encontró")
        st.caption("La opción 1 es la recomendada. Las otras dos son planes distintos, por si conviene otro equilibrio "
                   "entre dinero, sobrantes y tiempo.")
        etiquetas = [f"Opción {n}" + (" · recomendada" if n == 1 else "") for n in range(1, len(tres) + 1)]
        for numero, (zona, elegido) in enumerate(zip(st.tabs(etiquetas), tres), start=1):
            with zona:
                plan = elegido["individuo"].plan
                if elegido["repetido"]:
                    st.warning("Esta opción repite el mismo acomodo de otra ya mostrada.")
                costo, sobrantes, tiempo = triple_legible(plan.objetivos)
                st.write(f"Material ${costo:,.0f} · {sobrantes} sobrantes · {duracion(tiempo)} de máquina · "
                         f"calificación {elegido['individuo'].aptitud:.3f}")
                mostrar_opcion(problema, plan, numero)

        st.subheader("Las tres opciones y la forma sencilla, lado a lado")
        st.plotly_chart(figura_informe(
            [(f"Opción {n}", informe_economico(problema, el["individuo"].plan)) for n, el in enumerate(tres, start=1)]
            + [("Forma sencilla", informe_economico(problema, ffd))]
        ), width="stretch", key="informe_general")
        with st.expander("Ver la tabla comparativa y en qué se va el tiempo de máquina"):
            st.dataframe(pd.DataFrame(
                [fila_resumen(f"Opción {n}", el["individuo"].plan, el["individuo"].aptitud, el["individuo"].rango,
                              el["repetido"]) for n, el in enumerate(tres, start=1)]
                + [fila_resumen("Forma sencilla", ffd, aptitud(ffd.objetivos, resultado.referencias))]
            ), hide_index=True, width="stretch")
            st.plotly_chart(figura_desglose_tiempo(
                [(f"Opción {n}", el["individuo"].plan) for n, el in enumerate(tres, start=1)]
                + [("Forma sencilla", ffd)],
                problema.t_carga_ms, problema.t_corte_ms, problema.t_ajuste_ms,
            ), width="stretch", key="desglose")

        st.subheader("Descargar resultados")
        ag, base = resultado.frente_archivo, ffd.objetivos
        comparacion = {
            "forma_sencilla_C_F_T": list(triple_legible(base)),
            "algoritmo_no_dominados_C_F_T": [list(triple_legible(t)) for t in ag],
            "forma_sencilla_superada_por_algoritmo": any(
                all(x <= y for x, y in zip(t, base)) and t != base for t in ag),
        }
        d1, d2, d3 = st.columns(3)
        d1.download_button("Hoja de corte (CSV)", csv_hoja_de_corte(tres), file_name="cortegen_hoja_de_corte.csv",
                           mime="text/csv", width="stretch")
        d2.download_button("Resultados e informe (CSV)", csv_resultados(problema, tres),
                           file_name="cortegen_resultados.csv", mime="text/csv", width="stretch")
        d3.download_button("Todo el cálculo (JSON)",
                           json.dumps(exportar_json(problema, resultado, tres, comparacion), ensure_ascii=False, indent=2),
                           file_name="cortegen_ejecucion.json", mime="application/json", width="stretch")

        with st.expander("Datos técnicos de la ejecución"):
            a, b, c = st.columns(3)
            a.metric("Evaluaciones", resultado.evaluaciones)
            b.metric("Tiempo de cómputo", f"{resultado.tiempo_computo_s:.2f} s")
            c.metric("Planes no dominados", len(resultado.frente_archivo))
            st.caption(f"{resultado.motivo_parada} Semilla {resultado.config.semilla}. Mutación por gen: "
                       f"{resultado.p_mutacion_usada:.4f} ({resultado.genes_mutados} genes mutados en total).")


# ===================================================================== 4 · TALLER
with paso_taller:
    if salida is None:
        st.info(SIN_RESULTADOS)
    else:
        problema, tres = salida["problema"], salida["tres"]
        opciones = {f"Opción {n}" + (" (recomendada)" if n == 1 else ""): el["individuo"].plan
                    for n, el in enumerate(tres, start=1)}
        opciones["Forma sencilla"] = salida["ffd"]
        guia("<b>¿Qué hay aquí?</b> El plan visto como si estuvieras en la mesa de corte. Elige qué quieres ver.")
        modo_taller = st.radio(
            "Qué quieres ver", ["Cortar en 3D", "Carrera contra la forma sencilla", "Ver un plan cortándose"],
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
            st.caption("Los anillos de color marcan dónde corta el plan. El grosor del perfil está exagerado para que se "
                       "vea; los largos sí están a escala.")
        else:
            if modo_taller.startswith("Carrera"):
                st.markdown("Los dos planes trabajan al mismo tiempo en dos mesas. Presiona Reproducir: gana el que "
                            "termina primero y abajo se ve cuánto gastó y cuánto sobró cada uno.")
                carriles = [("Algoritmo genético (opción 1)", tres[0]["individuo"].plan),
                            ("Forma sencilla", salida["ffd"])]
            else:
                st.markdown("Cada barra entra a la mesa, el tope se ajusta a la medida, el disco corta y la pieza cae "
                            "en la caja de su cliente. Lo que sobra va al estante gris.")
                elegido_taller = st.selectbox("Plan", list(opciones), key="plan_2d")
                carriles = [(elegido_taller, opciones[elegido_taller])]
            componentes.html(html_taller(datos_simulacion(problema, carriles)),
                             height=70 + 362 * len(carriles) + (60 if len(carriles) == 2 else 10), scrolling=False)
            st.caption("Barras lisas: compradas. Barras rayadas: retazos guardados. El reloj usa los mismos tiempos con "
                       "los que se calcula el tiempo de máquina, así que la animación dura lo mismo que el plan.")


# ================================================================ PARA EL MAESTRO
with paso_maestro:
    guia("Resumen del modelo para revisarlo rápido. Todo lo que aparece aquí es lo que usa el programa por dentro.")

    st.subheader("Problema")
    st.write("Un taller corta barras de aluminio para surtir pedidos de varios clientes. Hay que decidir de qué barra "
             "sale cada pieza para gastar poco, dejar pocos sobrantes y tardar poco. Son tres metas que a veces chocan "
             "entre sí, por eso se usa un algoritmo genético multiobjetivo (NSGA-II).")

    st.subheader("Variables de decisión")
    st.write("Para cada pieza el algoritmo decide cuatro cosas. Cada decisión se guarda como un número entre 0 y 1, "
             "así que un plan completo es una lista de 4 números por pieza (el cromosoma).")
    st.dataframe(pd.DataFrame([
        {"Decisión": "Orden", "Qué significa": "En qué turno se acomoda la pieza"},
        {"Decisión": "Barra", "Qué significa": "En cuál barra abierta va, o si se abre otra"},
        {"Decisión": "Calidad del aluminio", "Qué significa": "La que pidió el cliente o una mejor, nunca una peor"},
        {"Decisión": "Compra o retazo", "Qué significa": "Comprar una barra nueva (y de qué largo) o usar un retazo guardado"},
    ]), hide_index=True, width="stretch")
    st.caption("El número de barras no se elige directamente: sale de estas decisiones.")

    st.subheader("Base de conocimiento")
    st.markdown("- Barras que se pueden comprar: perfil, calidad, largo y precio.\n"
                "- Retazos guardados: perfil, calidad, largo y cuántos hay. No cuestan.\n"
                "- Calidades de aluminio con su nivel.\n"
                "- Datos de la máquina: lo que se come el disco, tiempos de carga, corte y cambio de medida, y su costo "
                "por hora.\n"
                "Todo se llena en el paso «1 · Datos».")

    st.subheader("Qué se optimiza")
    st.write("Las tres cantidades se quieren lo más bajas posible:")
    st.latex(r"C = \text{suma de los precios de las barras compradas} \quad \text{(los retazos valen 0)}")
    st.latex(r"F = \text{número de barras que terminan con sobrante}")
    st.latex(r"T = 30\,\text{s} \times \text{barras} + 10\,\text{s} \times \text{cortes} + 20\,\text{s} \times "
             r"\text{cambios de medida}")
    st.write("Para comparar planes con un solo número se usa la **calificación** (aptitud). Cada objetivo se compara "
             "con lo que logra la forma sencilla de cortar (_ref); mientras más bajo el objetivo, más alto el resultado:")
    st.latex(r"A = \frac{1}{1 + C/C_{ref}} \times \frac{1}{1 + F/F_{ref}} \times \frac{1}{1 + T/T_{ref}}")
    st.caption("Los 30, 10 y 20 segundos son los valores de ejemplo; se cambian en el paso 1, parte C.")

    st.subheader("Reglas que siempre se cumplen")
    st.markdown("- Cada pieza del pedido sale exactamente una vez.\n"
                "- La pieza sale de su mismo tipo de perfil y de su calidad o una mejor.\n"
                "- Lo que se corta de una barra más lo que se come el disco no pasa del largo de la barra.\n"
                "- No se usan más retazos de los que hay guardados.")

    st.subheader("Estructuras de datos")
    st.markdown("- **Plan (cromosoma):** lista de 4 números entre 0 y 1 por pieza.\n"
                "- **Pieza:** cliente, perfil, medida, calidad mínima y precio de venta.\n"
                "- **Barra disponible:** de compra o retazo, con perfil, calidad, largo, precio y existencias.\n"
                "- **Plan decodificado:** lista de barras, cada una con sus piezas en orden de corte y su sobrante.\n"
                "- **Calidades:** tabla de aleación con su nivel.")

    st.subheader("Salidas")
    st.markdown("- Tres planes de corte, con su dibujo y su hoja de corte (paso 3).\n"
                "- Informe económico: ingreso por cliente, material, máquina y ganancia (paso 3).\n"
                "- Gráfica de cómo mejora el algoritmo en cada ronda (paso 2).\n"
                "- Comparación contra la forma sencilla de cortar (pasos 3 y 4).")

    with st.expander("Rango de cada variable con los datos actuales"):
        try:
            problema_actual = armar_problema()
        except ErrorDeValidacion as error:
            st.warning("Los datos tienen errores; corrígelos en el paso 1.")
            for mensaje in error.errores:
                st.error(mensaje)
        else:
            st.dataframe(pd.DataFrame(rangos(problema_actual)), hide_index=True, width="stretch")
            c_ref, f_ref, t_ref = triple_legible(referencias_aptitud(problema_actual))
            st.write(f"Referencias de la forma sencilla para este pedido: C_ref = ${c_ref:,.2f}, "
                     f"F_ref = {f_ref}, T_ref = {t_ref:g} s.")

    st.subheader("Pruebas de rendimiento")
    st.write("Diez pruebas que muestran que el programa da buenos resultados: tres principales y siete que las "
             "respaldan desde otro ángulo (otras semillas, comparar contra probar al azar, otros pedidos). "
             "Tardan alrededor de un minuto.")
    if st.button("Ejecutar los casos de rendimiento"):
        avance = st.progress(0.0, text="Ejecutando pruebas...")
        st.session_state.rendimiento = ejecutar_rendimiento(
            al_avanzar=lambda k, total: avance.progress(k / total, text=f"Prueba {k} de {total}")
        )
        avance.empty()
    rendimiento = st.session_state.get("rendimiento")
    if rendimiento:
        st.metric("Casos cumplidos", f"{sum(c['correcto'] for c in rendimiento)} de {len(rendimiento)}")
        for caso in rendimiento:
            with st.expander(f"{caso['id']}. {caso['nombre']}: {'cumple' if caso['correcto'] else 'NO CUMPLE'}"
                             + (f" (respalda a {caso['respalda']})" if caso.get("respalda") else "")):
                st.write(caso["demuestra"])
                st.write(f"Se espera: {caso['esperado']}.")
                st.write(f"Resultado: {caso['obtenido']}.")
                if caso.get("barras"):
                    st.plotly_chart(figura_barras(caso["barras"], ""), width="stretch", key=f"rend_{caso['id']}")
                if caso.get("planes"):
                    problema_caso, plan_ag, plan_ffd = caso["planes"]
                    largo = max(f.longitud_mm for f in problema_caso.fuentes)
                    col_ag, col_ffd = st.columns(2)
                    col_ag.markdown("**Algoritmo genético**")
                    col_ag.plotly_chart(figura_plan(plan_ag, problema_caso.perdida_corte_mm, problema_caso.clientes,
                                                    largo, compacta=True), width="stretch", key="rend_plan_ag")
                    col_ffd.markdown("**Forma sencilla**")
                    col_ffd.plotly_chart(figura_plan(plan_ffd, problema_caso.perdida_corte_mm, problema_caso.clientes,
                                                     largo, compacta=True), width="stretch", key="rend_plan_ffd")
                if caso.get("frentes"):
                    for zona, (titulo, frente) in zip(st.columns(2), caso["frentes"].items()):
                        zona.markdown(f"**{titulo}**")
                        zona.dataframe(pd.DataFrame([dict(zip(("Material (MXN)", "Sobrantes", "Tiempo (s)"),
                                                              triple_legible(t))) for t in frente]),
                                       hide_index=True, width="stretch")
    st.caption(f"CorteGen versión {__version__}")
