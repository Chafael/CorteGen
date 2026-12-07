"""Interfaz de CorteGen. Se abre con:  streamlit run app.py

La app sigue lo que pasa en un taller: se captura el pedido de un cliente, se cotiza, se acepta y se revisan sus
cortes. Todo el cálculo vive en el paquete cortegen; aquí solo se muestra.
"""
import json
from datetime import datetime

import pandas as pd
import streamlit as st
import streamlit.components.v1 as componentes

from cortegen import __version__
from cortegen.aptitud import aptitud
from cortegen.excel import excel_pedido
from cortegen.graficas import figura_barras, figura_desglose_tiempo, figura_evolucion, figura_informe, figura_plan
from cortegen.modelo import ErrorDeValidacion, crear_problema
from cortegen.nsga2 import ConfigAG, ejecutar_ag
from cortegen.pedido import describir_calidad, retazos_usados, sobrantes_del_plan, ubicar_piezas_extra
from cortegen.pedidos import cargar_almacen, cargar_datos, generar_pedido
from cortegen.plan import informe_economico, operaciones, verificar_plan
from cortegen.referencias import first_fit_decreasing
from cortegen.rendimiento import ejecutar_casos as ejecutar_rendimiento
from cortegen.resultados import csv_plan, exportar_json, fila_resumen, seleccionar_tres, tabla_informe, triple_legible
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
  /* Menú de secciones */
  [data-testid="stButtonGroup"] button { min-height: 44px; padding: 6px 18px; }
  [data-testid="stButtonGroup"] button p { font-size: 1.08rem; }
  /* Almacén y calidades en tarjetas */
  .rejilla { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; margin: 6px 0 14px 0; }
  .tarjeta { background: var(--cg-tarjeta); border: 1px solid var(--cg-borde); border-radius: 10px; padding: 12px 14px;
    box-shadow: var(--cg-sombra-sm); font-size: 0.98rem; line-height: 1.45; }
  .tarjeta .cabeza { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 4px 8px; }
  .tarjeta .clave { font: 600 0.85rem "Fira Code", monospace; color: var(--cg-texto-suave); }
  .tarjeta .grande { font-size: 1.35rem; font-weight: 700; color: var(--cg-texto); }
  .tarjeta .suave { color: var(--cg-texto-suave); font-size: 0.92rem; }
  .medidor { height: 12px; border-radius: 4px; background: linear-gradient(#eef0f3, #c9ced6 55%, #dfe3e8);
    border: 1px solid #94A3B8; margin: 8px 0 4px 0; }
  .fondo-medidor { background: var(--cg-tenue); border-radius: 5px; }
  .calidad { display: inline-block; border-radius: 999px; padding: 1px 10px; font-size: 0.85rem; font-weight: 600;
    white-space: nowrap; flex-shrink: 0; }
  .calidad.n1 { background: #E0F2FE; color: #075985; } .calidad.n2 { background: #FEF3C7; color: #92400E; }
  .calidad.n3 { background: #EDE9FE; color: #5B21B6; } .calidad.n4 { background: #FEE2E2; color: #991B1B; }
  .fuerza { height: 10px; border-radius: 5px; background: var(--cg-secundario); }
</style>
""", unsafe_allow_html=True)

DATOS = cargar_datos()
EJEMPLO = DATOS["escenarios"][0]
ALMACEN_INICIAL = cargar_almacen()
PARAMETROS = DATOS["parametros"]
VISTAS = ["Nuevo pedido", "Pedidos", "Almacén", "Configuración", "Acerca del proyecto"]

ALMACEN_COLUMNAS = {
    "materiales": ["aleacion", "nivel"],
    "catalogo": ["id", "perfil", "aleacion", "longitud_mm", "precio_mxn"],
    "inventario": ["id", "perfil", "aleacion", "longitud_mm", "cantidad"],
}
PEDIDO_COLUMNAS = ["perfil", "longitud_mm", "cantidad", "aleacion_minima", "precio_venta_mxn"]
NUMERICAS = {"nivel": "Int64", "longitud_mm": "Int64", "cantidad": "Int64", "precio_mxn": "float64",
             "precio_venta_mxn": "float64"}


def tabla(filas: list, columnas: list[str]) -> pd.DataFrame:
    """DataFrame con las columnas y tipos de cada tabla."""
    datos = pd.DataFrame([[f[c] for c in columnas] for f in filas] if filas and isinstance(filas[0], dict) else filas,
                         columns=columnas)
    for columna in columnas:
        datos[columna] = datos[columna].astype(NUMERICAS.get(columna, "string"))
    return datos


def filas_de(datos: pd.DataFrame) -> list[tuple]:
    """Quita los renglones totalmente vacíos y devuelve tuplas simples."""
    limpia = datos.dropna(how="all")
    return [tuple(None if pd.isna(v) else v for v in fila) for fila in limpia.itertuples(index=False)]


def guia(html: str) -> None:
    st.markdown(f'<div class="guia">{html}</div>', unsafe_allow_html=True)


def duracion(segundos: float) -> str:
    """9 min 20 s en lugar de 560 s."""
    minutos, resto = divmod(round(segundos), 60)
    return f"{minutos} min {resto} s" if minutos else f"{resto} s"


def pesos(centavos: float) -> str:
    signo = "-" if centavos < 0 else ""
    return f"{signo}${abs(centavos) / 100:,.0f}"


# ------------------------------------------------------------------- estado inicial
if "almacen" not in st.session_state:
    st.session_state.almacen = {nombre: tabla(ALMACEN_INICIAL[nombre], columnas) for nombre, columnas in ALMACEN_COLUMNAS.items()}
    ejemplo_cliente = "Herrería San José"
    st.session_state.cliente = ejemplo_cliente
    st.session_state.borrador = tabla([f for f in EJEMPLO["pedido"] if f["cliente"] == ejemplo_cliente], PEDIDO_COLUMNAS)
    st.session_state.version = 0
    st.session_state.cotizacion = None
    st.session_state.pedidos = []
    st.session_state.config = {
        "perdida": PARAMETROS["perdida_por_corte_mm"], "t_carga": float(PARAMETROS["tiempo_carga_s"]),
        "t_corte": float(PARAMETROS["tiempo_corte_s"]), "t_ajuste": float(PARAMETROS["tiempo_ajuste_s"]),
        "tarifa": float(PARAMETROS["tarifa_maquina_mxn_h"]), "precio_metro": 130.0,
        "poblacion": 50, "generaciones": 200, "p_cruce": 0.8, "semilla": 42,
    }
    st.session_state.vista = "Nuevo pedido"
if "vista_siguiente" in st.session_state:          # cambio de sección pedido por el programa
    st.session_state.vista = st.session_state.pop("vista_siguiente")

almacen, config = st.session_state.almacen, st.session_state.config
niveles = {a: int(n) for a, n in filas_de(almacen["materiales"]) if a and n}
nivel_max = max(niveles.values(), default=1)
CALIDAD = {a: describir_calidad(a, n, nivel_max) for a, n in niveles.items()}


def nombre_calidad(aleacion: str) -> str:
    c = CALIDAD.get(aleacion)
    return f"{c['nombre']} ({aleacion})" if c else str(aleacion)


def armar_problema(cliente: str, renglones: list[tuple]):
    return crear_problema(
        filas_de(almacen["materiales"]), filas_de(almacen["catalogo"]), filas_de(almacen["inventario"]),
        [(cliente, *r) for r in renglones], config["perdida"], config["t_carga"], config["t_corte"],
        config["t_ajuste"], config["tarifa"],
    )


# ------------------------------------------------------------------------ portada
st.markdown("""
<div class="portada">
  <h1>CorteGen</h1>
  <p>Cotiza y planea los cortes de aluminio de cada pedido: gasta menos material, deja menos sobrantes y usa menos
  tiempo de máquina.</p>
  <div class="pasos"><span><b>1</b>Captura el pedido</span><span><b>2</b>Revisa la cotización</span>
  <span><b>3</b>Realiza el pedido</span><span><b>4</b>Mira sus cortes</span></div>
</div>
""", unsafe_allow_html=True)
vista = st.segmented_control("Sección", VISTAS, key="vista", label_visibility="collapsed") or "Nuevo pedido"


# ================================================================== NUEVO PEDIDO
# La página de Streamlit se desplaza dentro de su contenedor principal; este script lo regresa arriba.
SUBIR_AL_INICIO = """<script>
const doc = window.parent.document;
for (const sel of ['[data-testid="stMain"]', '[data-testid="stAppViewContainer"]', "section.main"]) {
  const el = doc.querySelector(sel); if (el) el.scrollTo({ top: 0, behavior: "smooth" });
}
window.parent.scrollTo({ top: 0, behavior: "smooth" });
</script>"""


def comparacion_en_palabras(r, f) -> str:
    """Diferencias del plan contra la forma sencilla de cortar, dichas como en el taller."""
    def plural(n, palabra):
        return f"{n} {palabra}{'s' if n > 1 else ''}"
    partes = []
    if r[0] != f[0]:
        partes.append(f"ahorra {pesos(f[0] - r[0])} en material" if r[0] < f[0] else f"gasta {pesos(r[0] - f[0])} más")
    if r[1] != f[1]:
        partes.append(f"deja {plural(f[1] - r[1], 'sobrante')} menos" if r[1] < f[1]
                      else f"deja {plural(r[1] - f[1], 'sobrante')} más")
    if r[2] != f[2]:
        partes.append(f"termina {duracion((f[2] - r[2]) / 1000)} antes" if r[2] < f[2]
                      else f"tarda {duracion((r[2] - f[2]) / 1000)} más")
    if not partes:
        return "Sale igual que cortar de la forma sencilla: en este pedido no había nada que mejorar."
    return ("Comparado con cortar de la forma sencilla (primero las piezas más largas), "
            + ", ".join(partes[:-1]) + (" y " if len(partes) > 1 else "") + partes[-1] + ".")


def texto_opcion(n: int, individuo) -> str:
    plan = individuo.plan
    return (f"Opción {n}{' (recomendada)' if n == 1 else ''}: material {pesos(plan.costo_centavos)} · "
            f"{plan.sobrantes} sobrantes · {duracion(plan.tiempo_ms / 1000)} de máquina")


def ver_cortes_3d(problema, plan, titulo: str) -> None:
    """Los cortes del plan en 3D: se cortan solos, barra por barra, y al final se ven todas las barras cortadas."""
    st.markdown("**Míralo cortarse en 3D**")
    st.caption("Cada barra entra a la mesa, el disco corta cada pieza y la pieza va a la fila de su barra, atrás de la "
               "mesa. Al terminar se ven todas las barras ya cortadas para compararlas. Puedes pausar, cambiar la "
               "velocidad, repetir y girar la vista con el mouse.")
    componentes.html(html_taller3d(datos_3d(problema, plan, titulo)), height=710, scrolling=False)


def mostrar_cotizacion(cot: dict) -> None:
    with st.container(border=True):
            st.subheader(f"Cotización para {cot['cliente']}")
            problema, tres = cot["problema"], cot["tres"]
            eleccion = st.radio("Forma de cortar", list(range(len(tres))), key="opcion_cotizacion",
                                format_func=lambda k: texto_opcion(k + 1, tres[k]["individuo"]),
                                help="El programa encontró tres formas buenas. La primera es la que más conviene.")
            plan = tres[eleccion]["individuo"].plan
            informe = informe_economico(problema, plan)
            compradas = plan.barras_compradas
            st.markdown(
                f'<div class="veredicto"><div class="titulo">Precio para el cliente: {pesos(informe["ingreso"])}</div>'
                f'Se usan <b>{len(plan.barras)} barras</b> ({compradas} nueva{"s" if compradas != 1 else ""} y '
                f'{plan.retazos_usados} retazo{"s" if plan.retazos_usados != 1 else ""} del almacén). '
                f'Tu material cuesta <b>{pesos(informe["material"])}</b> y la máquina <b>{pesos(informe["maquinaria"])}</b>, '
                f'así que {"ganas" if informe["utilidad"] >= 0 else "pierdes"} <b>{pesos(abs(informe["utilidad"]))}</b>. Cortarlo toma <b>{duracion(plan.tiempo_ms / 1000)}</b> '
                f'y al cliente se le entregan <b>{plan.sobrantes} sobrantes</b>, porque esas barras las paga.<br>'
                f'{comparacion_en_palabras(plan.objetivos, cot["ffd"].objetivos)}</div>', unsafe_allow_html=True)
            st.markdown("**Así se cortarían las barras.** Cada fila es una barra; el color es la medida que sale de ella; "
                        "lo gris del final es el sobrante. Las barras rayadas son retazos del almacén.")
            st.plotly_chart(figura_plan(plan, problema.perdida_corte_mm, problema.clientes, por_medida=True),
                            width="stretch", key="cotizacion_plan")
            st.info("Si al cliente le parece bien, baja al final de la página y presiona «Realizar pedido».")


def realizar_pedido(cot: dict) -> None:
    """Guarda el pedido con la forma de cortar elegida, descuenta los retazos y abre la sección Pedidos."""
    eleccion = st.session_state.get("opcion_cotizacion", 0)
    plan = cot["tres"][eleccion]["individuo"].plan
    usados = retazos_usados(plan)
    inventario = almacen["inventario"].copy()
    for fila in inventario.index:
        if inventario.at[fila, "id"] in usados:
            inventario.at[fila, "cantidad"] = int(inventario.at[fila, "cantidad"]) - usados[inventario.at[fila, "id"]]
    almacen["inventario"] = inventario
    numero = len(st.session_state.pedidos) + 1
    st.session_state.pedidos.append({
        "numero": numero, "cliente": cot["cliente"], "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "problema": cot["problema"], "resultado": cot["resultado"], "tres": cot["tres"], "ffd": cot["ffd"],
        "opcion": eleccion + 1, "plan": plan, "sobrantes": sobrantes_del_plan(plan), "extras": [],
    })
    st.session_state.cotizacion = None
    st.session_state.pedido_abierto = numero
    st.session_state.vista_siguiente = "Pedidos"
    st.rerun()


if vista == "Nuevo pedido":
    if st.session_state.pop("subir", False):
        componentes.html(SUBIR_AL_INICIO, height=0)
    if st.session_state.cotizacion is not None:
        mostrar_cotizacion(st.session_state.cotizacion)
        st.subheader("Cambiar el pedido")
        st.caption("Si cambias algo, presiona «Cotizar» otra vez.")
    guia("<b>Paso 1.</b> Escribe quién es el cliente y qué piezas quiere. <b>Paso 2.</b> Presiona «Cotizar». "
         "<b>Paso 3.</b> Si al cliente le parece, presiona «Realizar pedido» al final de la página y el pedido pasa a la sección «Pedidos».")
    st.session_state.cliente = st.text_input("Cliente", st.session_state.cliente, placeholder="Nombre del cliente")

    st.subheader("¿Qué piezas quiere?")
    st.caption("Un renglón por medida. Da clic en una celda para cambiarla; el renglón gris de abajo sirve para "
               "agregar otra medida.")
    perfiles = sorted({f[1] for f in filas_de(almacen["catalogo"]) if f[1]})
    borrador = st.data_editor(
        st.session_state.borrador, num_rows="dynamic", width="stretch", key=f"borrador_{st.session_state.version}",
        column_config={
            "perfil": st.column_config.SelectboxColumn("Tipo de perfil", options=perfiles, required=True),
            "longitud_mm": st.column_config.NumberColumn("Medida (mm)", min_value=1, step=1, required=True),
            "cantidad": st.column_config.NumberColumn("Cuántas piezas", min_value=1, step=1, required=True),
            "aleacion_minima": st.column_config.SelectboxColumn(
                "Calidad", options=list(niveles), required=True,
                help="Abajo de la tabla está para qué sirve cada calidad."),
            "precio_venta_mxn": st.column_config.NumberColumn("Precio por pieza (MXN)", min_value=0.0, format="$%.2f"),
        },
    )
    st.markdown("**¿Qué calidad elijo?**")
    st.markdown('<div class="rejilla">' + "".join(
        f'<div class="tarjeta"><div class="cabeza"><span class="grande">{c["nombre"]}</span>'
        f'<span class="calidad n{min(c["nivel"], 4)}">{c["aleacion"]}</span></div>'
        f'<div class="suave">{c["uso"]}</div><div class="suave" style="margin-top:6px">Resistencia'
        + (f' (aguanta {c["fluencia_mpa"]} MPa antes de deformarse)' if c["fluencia_mpa"] else "") + '</div>'
        f'<div class="fondo-medidor"><div class="fuerza" style="width:{c["resistencia"] * 100:.0f}%"></div></div></div>'
        for c in CALIDAD.values()) + "</div>", unsafe_allow_html=True)
    st.caption("El número es la aleación y la letra el tratamiento: T5 se endurece en horno y T6 lleva el tratamiento "
               "completo, por eso resiste más. Si conviene, una pieza puede salir de una calidad mejor que la pedida, "
               "pero nunca de una peor. Resistencias mínimas según las normas ASTM B221 y B241.")

    piezas_total = int(pd.to_numeric(borrador["cantidad"], errors="coerce").fillna(0).sum())
    precio_total = float((pd.to_numeric(borrador["cantidad"], errors="coerce").fillna(0)
                          * pd.to_numeric(borrador["precio_venta_mxn"], errors="coerce").fillna(0)).sum())
    st.write(f"**{piezas_total} piezas** en total · precio de las piezas: **${precio_total:,.2f}**")

    cot = st.session_state.cotizacion
    vigente = (cot is not None and cot["cliente"] == st.session_state.cliente.strip()
               and cot["renglones"] == filas_de(borrador))
    b1, b2 = st.columns([1, 3])
    if b1.button("Llenar al azar", width="stretch", help="Inventa un pedido para probar la app."):
        semilla_azar = st.session_state.get("semilla_azar", 7) + 1
        st.session_state.semilla_azar = semilla_azar
        nuevo = generar_pedido(filas_de(almacen["materiales"]), filas_de(almacen["catalogo"]), 5, 300, 2500, 1, 5, 1,
                               config["precio_metro"], semilla_azar, int(config["perdida"]))
        st.session_state.borrador = tabla([f[1:] for f in nuevo], PEDIDO_COLUMNAS)
        st.session_state.version += 1
        st.session_state.cotizacion = None
        st.rerun()
    cotizar = b2.button("Cotizar de nuevo" if vigente else "Cotizar", type="secondary" if vigente else "primary",
                        width="stretch")
    if vigente:
        st.divider()
        st.markdown("**¿Al cliente le parece la cotización de arriba?** Presiona «Realizar pedido» para guardarlo; "
                    "lo verás en la sección «Pedidos» con sus cortes en 3D.")
        if st.button("Realizar pedido", type="primary", width="stretch"):
            realizar_pedido(cot)
        st.caption("Los retazos del almacén que use este pedido se descuentan al realizarlo.")
    elif cot is not None:
        st.warning("Cambiaste el pedido después de cotizar: presiona «Cotizar» para actualizar la cotización.")

    if cotizar:
        st.session_state.borrador = borrador
        try:
            if not st.session_state.cliente.strip():
                raise ErrorDeValidacion(["Escribe el nombre del cliente."])
            renglones = filas_de(borrador)
            problema = armar_problema(st.session_state.cliente.strip(), renglones)
            ag = ConfigAG(int(config["poblacion"]), int(config["generaciones"]), float(config["p_cruce"]), None,
                          int(config["semilla"]))
            ag.validar()
        except ErrorDeValidacion as error:
            st.session_state.cotizacion = None
            st.error("Hay datos que revisar:")
            for mensaje in error.errores:
                st.error(mensaje)
        else:
            avance = st.progress(0.0, text="Buscando la mejor forma de cortar...")
            resultado = ejecutar_ag(problema, ag, al_avanzar=lambda g, total: avance.progress(
                (g + 1) / (total + 1), text=f"Buscando la mejor forma de cortar: ronda {g} de {total}"))
            avance.empty()
            st.session_state.cotizacion = {
                "cliente": st.session_state.cliente.strip(), "renglones": renglones, "problema": problema,
                "resultado": resultado, "tres": seleccionar_tres(resultado.poblacion),
                "ffd": first_fit_decreasing(problema),
            }
            st.session_state.subir = True
            st.rerun()

# ======================================================================= PEDIDOS
def instrucciones_de_corte(plan) -> None:
    for barra in plan.barras:
        origen = "retazo del almacén" if barra.fuente.es_inventario else "barra nueva"
        with st.container(border=True):
            st.markdown(f"**Barra {barra.id_barra}** · {origen} {barra.fuente.id} · {barra.fuente.perfil} · "
                        f"{nombre_calidad(barra.fuente.aleacion)} · {barra.fuente.longitud_mm} mm")
            pasos = [texto.replace("Etiquetar y guardar sobrante", "Entregar al cliente el sobrante")
                     .replace("Tomar del inventario", "Tomar del almacén") for texto in operaciones(barra)]
            st.markdown("\n".join(f"{paso}. {texto}" for paso, texto in enumerate(pasos, start=1)))


if vista == "Pedidos":
    pedidos = st.session_state.pedidos
    if not pedidos:
        st.info("Todavía no hay pedidos. Captura uno en «Nuevo pedido» y acéptalo.")
    else:
        numeros = [p["numero"] for p in pedidos]
        abierto = st.session_state.get("pedido_abierto", numeros[-1])
        numero = st.selectbox("Pedido", numeros, index=numeros.index(abierto) if abierto in numeros else len(numeros) - 1,
                              format_func=lambda n: f"Pedido {n} · {pedidos[n - 1]['cliente']} · "
                                                    f"{pedidos[n - 1]['problema'].n} piezas · {pedidos[n - 1]['fecha']}")
        st.session_state.pedido_abierto = numero
        pedido = pedidos[numero - 1]
        problema, plan, resultado = pedido["problema"], pedido["plan"], pedido["resultado"]
        informe = informe_economico(problema, plan)
        cargo_extra = sum(e["cargo_centavos"] for e in pedido["extras"])

        st.success(f"Pedido {numero} de {pedido['cliente']}, aceptado el {pedido['fecha']}. "
                   f"Se corta con la opción {pedido['opcion']}.")
        t1, t2, t3, t4, t5 = st.columns(5)
        t1.metric("Precio al cliente", pesos(informe["ingreso"] + cargo_extra))
        t2.metric("Tu ganancia", pesos(informe["utilidad"] + cargo_extra))
        t3.metric("Barras", len(plan.barras), help=f"{plan.barras_compradas} nuevas y {plan.retazos_usados} retazos.")
        t4.metric("Sobrantes para el cliente", plan.sobrantes)
        t5.metric("Tiempo de corte", duracion(plan.tiempo_ms / 1000))

        p_3d, p_cortes, p_cuentas, p_agregar, p_como = st.tabs(
            ["Cortes en 3D", "Instrucciones", "Cuentas", "Agregar piezas", "Cómo encontró este plan"])

        with p_cortes:
            st.markdown("**Así se cortan las barras.** Cada fila es una barra; el color es la medida que sale de ella; "
                        "lo gris del final es el sobrante.")
            st.plotly_chart(figura_plan(plan, problema.perdida_corte_mm, problema.clientes, por_medida=True),
                            width="stretch", key="pedido_plan")
            st.markdown("**Instrucciones para quien corta**, barra por barra:")
            instrucciones_de_corte(plan)
            if pedido["extras"]:
                st.markdown("**Piezas agregadas después:**")
                for extra in pedido["extras"]:
                    st.write(f"{extra['cantidad']} de {extra['medida_mm']} mm ({extra['perfil']}, "
                             f"{nombre_calidad(extra['aleacion'])}): sale " + "; ".join(m["de"] for m in extra["movimientos"]))
            d1, d2 = st.columns(2)
            d1.download_button(
                "Descargar el pedido en Excel", excel_pedido(
                    problema, plan, resultado, pedido["tres"], pedido["ffd"],
                    aptitud(pedido["ffd"].objetivos, resultado.referencias), pedido["cliente"], numero,
                    pedido["fecha"], pedido["opcion"], pedido["extras"], pedido["sobrantes"]),
                file_name=f"pedido_{numero}.xlsx", type="primary", width="stretch",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                help="Cuentas, hoja de corte, barras, sobrantes y cómo se calculó, cada cosa en su pestaña.")
            d2.download_button("Descargar solo la hoja de corte (CSV)", csv_plan(plan), width="stretch",
                               file_name=f"pedido_{numero}_hoja_de_corte.csv", mime="text/csv")

        with p_3d:
            ver_cortes_3d(problema, plan, f"Pedido {numero} · {pedido['cliente']}")

        with p_cuentas:
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("**Cuentas del pedido**")
                filas = tabla_informe(problema, plan)
                for extra in pedido["extras"]:
                    filas.insert(-1, {"Concepto": f"Piezas agregadas: {extra['cantidad']} de {extra['medida_mm']} mm",
                                      "Importe (MXN)": extra["cargo_centavos"] / 100})
                if pedido["extras"]:
                    filas[-1] = {"Concepto": "Utilidad", "Importe (MXN)": (informe["utilidad"] + cargo_extra) / 100}
                st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                             column_config={"Importe (MXN)": st.column_config.NumberColumn(format="$%.2f")})
            with col_b:
                st.markdown("**Revisión del plan**")
                chequeo = verificar_plan(problema, plan)
                for clave, texto in (("cantidades_ok", "Salen exactamente las piezas pedidas"),
                                     ("compatibilidad_ok", "Cada pieza sale de su perfil y de su calidad o una mejor"),
                                     ("existencias_ok", "No se usan más retazos de los que había"),
                                     ("capacidad_ok", "Ninguna barra se pasa de su largo")):
                    st.write(("Sí: " if chequeo[clave] else "ERROR: ") + texto)
            st.plotly_chart(figura_informe([("CorteGen", informe_economico(problema, plan)),
                                            ("Forma sencilla", informe_economico(problema, pedido["ffd"]))]),
                            width="stretch", key="pedido_informe")

        with p_agregar:
            st.markdown("Si el cliente quiere más piezas después de realizar el pedido, aquí se ve de dónde salen y cuánto se cobra. "
                        "Si la pieza cabe en uno de sus sobrantes, solo se cobra la pieza. Si no cabe, hay que comprar "
                        "otra barra y **se cobra la barra completa**.")
            perfiles_pedido = sorted({p.perfil for p in problema.piezas} | {f.perfil for f in problema.compras})
            e1, e2, e3, e4, e5 = st.columns(5)
            perfil_extra = e1.selectbox("Tipo de perfil", perfiles_pedido, key=f"extra_perfil_{numero}")
            aleacion_extra = e2.selectbox("Calidad", list(niveles), format_func=nombre_calidad, key=f"extra_cal_{numero}")
            medida_extra = e3.number_input("Medida (mm)", min_value=1, value=1000, step=10, key=f"extra_med_{numero}")
            cantidad_extra = e4.number_input("Cuántas", min_value=1, value=1, step=1, key=f"extra_cant_{numero}")
            precio_extra = e5.number_input("Precio por pieza (MXN)", min_value=0.0,
                                           value=round(config["precio_metro"] * medida_extra / 1000, 2),
                                           key=f"extra_precio_{numero}")
            propuesta = ubicar_piezas_extra(problema, pedido["sobrantes"], perfil_extra, aleacion_extra,
                                            int(medida_extra), int(cantidad_extra), round(precio_extra * 100))
            if not propuesta["ok"]:
                st.error(propuesta["motivo"])
            else:
                st.info("**Así saldría:**\n\n" + "\n".join(
                    f"- Pieza {k}: sale {m['de']}; se cobran {pesos(m['cobro_centavos'])}"
                    for k, m in enumerate(propuesta["movimientos"], start=1))
                    + f"\n\n**Total a cobrar: {pesos(propuesta['cargo_centavos'])}**")
                if st.button("Agregar al pedido", type="primary", key=f"extra_ok_{numero}"):
                    pedido["extras"].append({"perfil": perfil_extra, "aleacion": aleacion_extra,
                                             "medida_mm": int(medida_extra), "cantidad": int(cantidad_extra),
                                             "movimientos": propuesta["movimientos"],
                                             "cargo_centavos": propuesta["cargo_centavos"]})
                    pedido["sobrantes"] = propuesta["sobrantes"]
                    st.rerun()
            if pedido["sobrantes"]:
                st.caption("Sobrantes del cliente que todavía se pueden usar: " + ", ".join(
                    f"barra {s['barra']}: {s['largo_mm']} mm ({s['perfil']}, {nombre_calidad(s['aleacion'])})"
                    for s in pedido["sobrantes"]))

        with p_como:
            st.markdown("Para encontrar este plan, el programa usó un **algoritmo genético**: armó 50 formas de cortar al "
                        "azar, se quedó con las mejores, las combinó y les hizo pequeños cambios, como en la selección "
                        "natural. Lo repitió 200 veces. Cada vuelta se llama ronda (o generación).")
            st.markdown("La gráfica muestra la **calificación** del mejor plan de cada ronda (azul) y el promedio de todos "
                        "(naranja). La calificación junta dinero, sobrantes y tiempo en un solo número: más alto es mejor. "
                        "Que las líneas suban quiere decir que el programa fue encontrando planes cada vez mejores.")
            st.plotly_chart(figura_evolucion(resultado.historial, "A"), width="stretch", key="evo_A")
            with st.expander("Ver cómo bajaron el dinero, los sobrantes y el tiempo"):
                for objetivo in ("C", "F", "T"):
                    st.plotly_chart(figura_evolucion(resultado.historial, objetivo), width="stretch",
                                    key=f"evo_{objetivo}")
            with st.expander("Las tres opciones que encontró, comparadas con la forma sencilla"):
                tres = pedido["tres"]
                st.dataframe(pd.DataFrame(
                    [fila_resumen(f"Opción {n}", el["individuo"].plan, el["individuo"].aptitud, el["individuo"].rango,
                                  el["repetido"]) for n, el in enumerate(tres, start=1)]
                    + [fila_resumen("Forma sencilla", pedido["ffd"], aptitud(pedido["ffd"].objetivos,
                                                                              resultado.referencias))]
                ), hide_index=True, width="stretch")
                st.plotly_chart(figura_informe(
                    [(f"Opción {n}", informe_economico(problema, el["individuo"].plan)) for n, el in enumerate(tres, 1)]
                    + [("Forma sencilla", informe_economico(problema, pedido["ffd"]))]), width="stretch",
                    key="como_informe")
                st.plotly_chart(figura_desglose_tiempo(
                    [(f"Opción {n}", el["individuo"].plan) for n, el in enumerate(tres, 1)]
                    + [("Forma sencilla", pedido["ffd"])],
                    problema.t_carga_ms, problema.t_corte_ms, problema.t_ajuste_ms), width="stretch", key="como_tiempo")
            with st.expander("Datos técnicos"):
                a, b, c = st.columns(3)
                a.metric("Evaluaciones", resultado.evaluaciones)
                b.metric("Tiempo de cómputo", f"{resultado.tiempo_computo_s:.2f} s")
                c.metric("Planes no dominados", len(resultado.frente_archivo))
                st.download_button("Descargar todo el cálculo (JSON)", json.dumps(
                    exportar_json(problema, resultado, pedido["tres"], {
                        "forma_sencilla_C_F_T": list(triple_legible(pedido["ffd"].objetivos))}),
                    ensure_ascii=False, indent=2), file_name=f"pedido_{numero}.json", mime="application/json")


# ======================================================================= ALMACÉN
def tarjeta_barra(fila, largo_max: int, extra: str) -> str:
    _id, perfil, aleacion, largo, _ = fila
    c = CALIDAD.get(aleacion, {"nombre": aleacion, "nivel": 1})
    return (f'<div class="tarjeta"><div class="cabeza"><span class="grande">{perfil}</span>'
            f'<span class="clave">{_id}</span></div>'
            f'<span class="calidad n{min(int(c["nivel"]), 4)}">{c["nombre"]} · {aleacion}</span>'
            f'<div class="medidor" style="width:{100 * int(largo) / largo_max:.0f}%"></div>'
            f'<div class="cabeza"><span>{int(largo):,} mm</span><b>{extra}</b></div></div>')


if vista == "Almacén":
    guia("Esto es lo que el programa sabe del taller (su <b>base de conocimiento</b>): qué barras se pueden comprar, "
         "qué retazos hay guardados y qué calidades de aluminio existen. Con esto decide de dónde sale cada pieza.")
    catalogo, inventario = filas_de(almacen["catalogo"]), filas_de(almacen["inventario"])
    largo_max = max([int(f[3]) for f in catalogo + inventario if f[3]] + [1])

    st.subheader("Barras nuevas")
    st.caption("Se compran en la tienda las que hagan falta. Cada barra se paga completa.")
    st.markdown('<div class="rejilla">' + "".join(tarjeta_barra(f, largo_max, f"${float(f[4]):,.0f}")
                                                for f in catalogo if all(v is not None for v in f)) + "</div>",
                unsafe_allow_html=True)

    st.subheader("Retazos guardados")
    st.caption("Pedazos de trabajos anteriores que ya están pagados: usarlos no cuesta. Cuando un pedido usa uno, "
               "se descuenta de aquí.")
    st.markdown('<div class="rejilla">' + "".join(
        tarjeta_barra(f, largo_max, f"quedan {int(f[4])}" if int(f[4]) else "agotado")
        for f in inventario if all(v is not None for v in f)) + "</div>", unsafe_allow_html=True)

    st.subheader("Calidades de aluminio")
    st.caption("Una pieza puede salir de la calidad que pidió el cliente o de una mejor, nunca de una peor.")
    st.markdown('<div class="rejilla">' + "".join(
        f'<div class="tarjeta"><div class="cabeza"><span class="grande">{c["nombre"]}</span>'
        f'<span class="calidad n{min(c["nivel"], 4)}">{c["aleacion"]}</span></div>'
        f'<div class="suave">{c["uso"]}</div><div class="suave" style="margin-top:6px">Resistencia'
            + (f' (aguanta {c["fluencia_mpa"]} MPa antes de deformarse)' if c["fluencia_mpa"] else "") + '</div>'
        f'<div class="fondo-medidor"><div class="fuerza" style="width:{c["resistencia"] * 100:.0f}%"></div></div></div>'
        for c in CALIDAD.values()) + "</div>", unsafe_allow_html=True)

    with st.expander("Editar el almacén"):
        st.caption("Cambia lo que necesites y presiona «Guardar cambios».")
        editados = {}
        for nombre, titulo in (("catalogo", "Barras nuevas"), ("inventario", "Retazos guardados"),
                               ("materiales", "Calidades (mayor nivel, mejor aluminio)")):
            st.markdown(f"**{titulo}**")
            editados[nombre] = st.data_editor(almacen[nombre], num_rows="dynamic", width="stretch",
                                              key=f"editar_{nombre}_{st.session_state.version}")
        if st.button("Guardar cambios", type="primary"):
            st.session_state.almacen.update(editados)
            st.session_state.version += 1
            st.rerun()


# ================================================================= CONFIGURACIÓN
if vista == "Configuración":
    guia("No hace falta cambiar nada para usar la app. Estos datos ya traen valores normales de un taller.")
    st.subheader("Máquina de corte")
    st.caption("Sirven para calcular cuánto tarda cada pedido y cuánto cuesta usar la máquina; los dos datos aparecen "
               "en la cotización.")
    m1, m2, m3, m4, m5 = st.columns(5)
    config["perdida"] = m1.number_input("Lo que se come el disco (mm)", min_value=0, value=int(config["perdida"]),
                                        help="Cada corte desperdicia este grosor de aluminio.")
    config["t_carga"] = m2.number_input("Subir una barra (s)", min_value=0.0, value=float(config["t_carga"]))
    config["t_corte"] = m3.number_input("Hacer un corte (s)", min_value=0.0, value=float(config["t_corte"]))
    config["t_ajuste"] = m4.number_input("Cambiar la medida (s)", min_value=0.0, value=float(config["t_ajuste"]),
                                         help="Mover el tope cuando la siguiente pieza tiene otra medida.")
    config["tarifa"] = m5.number_input("Costo de la máquina (MXN/h)", min_value=0.0, value=float(config["tarifa"]))

    st.subheader("Precio sugerido")
    config["precio_metro"] = st.number_input("Precio de venta por metro (MXN)", min_value=0.0,
                                             value=float(config["precio_metro"]), step=5.0,
                                             help="Se usa para sugerir el precio al llenar un pedido al azar o al "
                                                  "agregar piezas.")

    st.subheader("Algoritmo genético")
    st.caption("Cuántos planes prueba en cada ronda y cuántas rondas hace. Con más, tarda más pero puede encontrar "
               "algo mejor.")
    a1, a2, a3, a4 = st.columns(4)
    config["poblacion"] = a1.number_input("Planes por ronda", min_value=3, value=int(config["poblacion"]))
    config["generaciones"] = a2.number_input("Rondas", min_value=0, value=int(config["generaciones"]), step=10)
    config["p_cruce"] = a3.slider("Probabilidad de combinar dos planes", 0.0, 1.0, float(config["p_cruce"]), 0.05)
    config["semilla"] = a4.number_input("Semilla", min_value=0, value=int(config["semilla"]),
                                        help="Con la misma semilla sale el mismo resultado.")


# ============================================================ ACERCA DEL PROYECTO
if vista == "Acerca del proyecto":
    st.subheader("¿Qué problema resuelve?")
    st.write("Un taller de aluminio recibe pedidos de piezas con distintas medidas, pero compra barras largas (por "
             "ejemplo de 6 metros). Hay que decidir de qué barra sale cada pieza. Si se acomoda mal, se compran barras "
             "de más, sobran pedazos que no sirven y la máquina tarda más. Con 20 piezas ya hay millones de formas de "
             "acomodarlas, así que no se pueden revisar todas a mano.")
    st.subheader("¿Cómo lo resuelve?")
    st.write("Con un algoritmo genético multiobjetivo (NSGA-II). Arma 50 planes al azar, los califica, cruza los "
             "mejores, les hace pequeñas mutaciones y repite 200 rondas. Busca a la vez gastar poco, dejar pocos "
             "sobrantes y tardar poco.")

    st.subheader("Variables de decisión")
    st.write("Para cada pieza el algoritmo decide cuatro cosas. Cada decisión es un número entre 0 y 1, así que un plan "
             "completo (el cromosoma) tiene 4 números por pieza.")
    st.markdown("- **Orden:** en qué turno se acomoda la pieza.\n"
                "- **Barra:** en cuál barra abierta va, o si se abre otra.\n"
                "- **Calidad del aluminio:** la que pidió el cliente o una mejor, nunca una peor.\n"
                "- **Compra o retazo:** comprar una barra nueva (y de qué largo) o usar un retazo del almacén.")

    st.subheader("Qué se optimiza")
    st.latex(r"C = \text{suma de los precios de las barras nuevas} \quad \text{(los retazos valen 0)}")
    st.latex(r"F = \text{número de barras que terminan con sobrante}")
    st.latex(r"T = 30\,\text{s} \times \text{barras} + 10\,\text{s} \times \text{cortes} + 20\,\text{s} \times "
             r"\text{cambios de medida}")
    st.write("Para comparar planes con un solo número se usa la calificación (aptitud). Cada objetivo se compara con lo "
             "que logra la forma sencilla de cortar (_ref):")
    st.latex(r"A = \frac{1}{1 + C/C_{ref}} \times \frac{1}{1 + F/F_{ref}} \times \frac{1}{1 + T/T_{ref}}")

    st.subheader("Reglas que siempre se cumplen")
    st.markdown("- Cada pieza pedida sale exactamente una vez.\n"
                "- La pieza sale de su mismo perfil y de su calidad o una mejor.\n"
                "- Lo cortado más lo que se come el disco no pasa del largo de la barra.\n"
                "- No se usan más retazos de los que hay en el almacén.\n"
                "- Si una pieza agregada no cabe en un sobrante, se cobra la barra nueva completa.")

    st.subheader("Base de conocimiento y estructuras de datos")
    st.markdown("- **Almacén:** barras nuevas (perfil, calidad, largo, precio), retazos (lo mismo más cuántos hay) y "
                "calidades con su nivel.\n"
                "- **Pedido:** cliente y renglones con perfil, medida, cantidad, calidad y precio por pieza.\n"
                "- **Cromosoma:** lista de 4 números entre 0 y 1 por pieza.\n"
                "- **Plan:** lista de barras, cada una con sus piezas en orden de corte y su sobrante.")

    st.subheader("Salidas")
    st.markdown("- Cotización con precio, ganancia, barras, sobrantes y tiempo.\n"
                "- Tres formas de cortar para elegir, con su dibujo.\n"
                "- Instrucciones de corte y cuentas del pedido.\n"
                "- Gráfica de cómo mejora el algoritmo ronda por ronda.\n"
                "- Comparación contra la forma sencilla y vista 3D de los cortes.")

    with st.expander("Pruebas de rendimiento (opcional)"):
        st.write("Diez pruebas que muestran que el programa da buenos resultados: tres principales y siete que las "
                 "respaldan (otras semillas, comparar contra probar al azar, otros pedidos). Tardan alrededor de un minuto.")
        if st.button("Ejecutar los casos de rendimiento"):
            avance = st.progress(0.0, text="Ejecutando pruebas...")
            st.session_state.rendimiento = ejecutar_rendimiento(
                al_avanzar=lambda k, total: avance.progress(k / total, text=f"Prueba {k} de {total}"))
            avance.empty()
        rendimiento = st.session_state.get("rendimiento")
        if rendimiento:
            st.metric("Casos cumplidos", f"{sum(c['correcto'] for c in rendimiento)} de {len(rendimiento)}")
            for caso in rendimiento:
                with st.container(border=True):
                    st.markdown(f"**{caso['id']}. {caso['nombre']}**: {'cumple' if caso['correcto'] else 'NO CUMPLE'}"
                                + (f" (respalda a {caso['respalda']})" if caso.get("respalda") else ""))
                    st.write(caso["demuestra"])
                    st.write(f"Se espera: {caso['esperado']}. Resultado: {caso['obtenido']}.")
                    if caso.get("barras"):
                        st.plotly_chart(figura_barras(caso["barras"], ""), width="stretch", key=f"rend_{caso['id']}")
    st.caption(f"CorteGen versión {__version__}")
