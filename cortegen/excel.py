"""Exportación del pedido a un libro de Excel con formato (estilo formal en azul).

Hojas: Resumen, Hoja de corte, Barras, Sobrantes, Opciones, Evolución y Configuración.
Las sumas, la utilidad y los porcentajes son fórmulas, así que se recalculan si alguien cambia un dato.
"""
import io

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import __version__
from .modelo import Problema
from .nsga2 import ResultadoAG
from .plan import Plan, informe_economico
from .resultados import hoja_de_corte, mxn, segundos

AZUL = "1F4E79"
AZUL_MEDIO = "2E75B6"
AZUL_CLARO = "DDEBF7"
GRIS = "595959"
BORDE = "BFBFBF"
FUENTE = "Arial"

_linea = Side(style="thin", color=BORDE)
_borde = Border(left=_linea, right=_linea, top=_linea, bottom=_linea)
_cabeza = PatternFill("solid", fgColor=AZUL)
_banda = PatternFill("solid", fgColor=AZUL_CLARO)
_total = PatternFill("solid", fgColor="BDD7EE")

PESOS = '"$"#,##0.00;-"$"#,##0.00;"-"'
ENTERO = "#,##0"


def _titulo(ws, texto: str, subtitulo: str, ancho: int) -> int:
    ws["A1"] = texto
    ws["A1"].font = Font(name=FUENTE, size=16, bold=True, color=AZUL)
    ws["A2"] = subtitulo
    ws["A2"].font = Font(name=FUENTE, size=10, italic=True, color=GRIS)
    for col in range(1, ancho + 1):
        ws.cell(row=3, column=col).border = Border(top=Side(style="medium", color=AZUL))
    ws.sheet_view.showGridLines = False
    return 4


def _tabla(ws, fila: int, columnas: list[str], filas: list[list], formatos: dict | None = None,
           banda_por=None) -> tuple[int, int]:
    """Escribe encabezado y filas. Devuelve (primera fila de datos, última fila de datos)."""
    formatos = formatos or {}
    for c, nombre in enumerate(columnas, start=1):
        celda = ws.cell(row=fila, column=c, value=nombre)
        celda.font = Font(name=FUENTE, bold=True, color="FFFFFF")
        celda.fill = _cabeza
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        celda.border = _borde
    ws.row_dimensions[fila].height = 32
    inicio = fila + 1
    grupo, sombreado = None, False
    for r, valores in enumerate(filas, start=inicio):
        if banda_por is not None:
            if valores[banda_por] != grupo:
                grupo, sombreado = valores[banda_por], not sombreado
        else:
            sombreado = (r - inicio) % 2 == 1
        for c, valor in enumerate(valores, start=1):
            celda = ws.cell(row=r, column=c, value=valor)
            celda.font = Font(name=FUENTE, size=10)
            celda.border = _borde
            corto = (isinstance(valor, str) and len(valor) <= 8) or (isinstance(valor, int)
                                                                       and columnas[c - 1] not in formatos)
            celda.alignment = Alignment(vertical="center", horizontal="center" if corto else None,
                                        wrap_text=isinstance(valor, str) and len(valor) > 30)
            if sombreado:
                celda.fill = _banda
            if columnas[c - 1] in formatos:
                celda.number_format = formatos[columnas[c - 1]]
    return inicio, inicio + len(filas) - 1


def _anchos(ws, anchos: list[int]) -> None:
    for c, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(c)].width = ancho


def _par(ws, fila: int, etiqueta: str, valor, formato: str | None = None, negrita: bool = False,
         relleno=None) -> None:
    a = ws.cell(row=fila, column=1, value=etiqueta)
    b = ws.cell(row=fila, column=2, value=valor)
    for celda in (a, b):
        celda.font = Font(name=FUENTE, size=11, bold=negrita)
        celda.border = _borde
        if relleno:
            celda.fill = relleno
    if formato:
        b.number_format = formato
    b.alignment = Alignment(horizontal="right")


def _seccion(ws, fila: int, texto: str) -> int:
    ws.cell(row=fila, column=1, value=texto).font = Font(name=FUENTE, size=12, bold=True, color=AZUL_MEDIO)
    return fila + 1


def excel_pedido(problema: Problema, plan: Plan, resultado: ResultadoAG, tres: list[dict], ffd: Plan,
                 aptitud_ffd: float, cliente: str, numero: int, fecha: str, opcion: int,
                 extras: list[dict] | None = None, sobrantes: list[dict] | None = None) -> bytes:
    """Libro de Excel con todo el pedido: cuentas, hoja de corte, barras, sobrantes y cómo se calculó."""
    extras = extras or []
    if sobrantes is None:
        sobrantes = [{"barra": b.id_barra, "perfil": b.fuente.perfil, "aleacion": b.fuente.aleacion,
                      "largo_mm": b.sobrante_mm} for b in plan.barras if b.sobrante_mm > 0]
    libro = Workbook()
    subtitulo = f"Cliente: {cliente} · Fecha: {fecha} · Forma de cortar: opción {opcion} · CorteGen {__version__}"

    # ---------------------------------------------------------------- Resumen
    ws = libro.active
    ws.title = "Resumen"
    fila = _titulo(ws, f"Pedido {numero}: {cliente}", subtitulo, 2) + 1
    inf = informe_economico(problema, plan)

    fila = _seccion(ws, fila, "Cuentas del pedido")
    f_ingreso = fila
    _par(ws, fila, "Precio para el cliente (piezas del pedido)", mxn(inf["ingreso"]), PESOS)
    _par(ws, fila + 1, f"Material ({inf['barras_compradas']} barras nuevas; los retazos no cuestan)",
         mxn(inf["material"]), PESOS)
    _par(ws, fila + 2, f"Máquina ({segundos(plan.tiempo_ms):g} s a ${mxn(problema.tarifa_maquina_centavos_h):,.2f} "
                       "por hora)", mxn(inf["maquinaria"]), PESOS)
    fila += 3
    if extras:
        _par(ws, fila, "Piezas agregadas después", mxn(sum(e["cargo_centavos"] for e in extras)), PESOS)
        f_extra = fila
        fila += 1
    formula = f"=B{f_ingreso}-B{f_ingreso + 1}-B{f_ingreso + 2}" + (f"+B{f_extra}" if extras else "")
    _par(ws, fila, "Ganancia", formula, PESOS, negrita=True, relleno=_total)
    fila += 2

    fila = _seccion(ws, fila, "Plan de corte")
    entregados = len(sobrantes)
    datos = [
        ("Piezas", len(problema.piezas), ENTERO),
        ("Barras usadas", len(plan.barras), ENTERO),
        ("Barras nuevas", plan.barras_compradas, ENTERO),
        ("Retazos del almacén", plan.retazos_usados, ENTERO),
        ("Cortes", plan.cortes, ENTERO),
        ("Ajustes de tope", plan.ajustes, ENTERO),
        ("Tiempo de máquina (min)", round(segundos(plan.tiempo_ms) / 60, 2), "0.00"),
        ("Sobrantes que se entregan al cliente", entregados, ENTERO),
    ]
    for etiqueta, valor, formato in datos:
        _par(ws, fila, etiqueta, valor, formato)
        fila += 1
    fila += 1

    if extras:
        fila = _seccion(ws, fila, "Piezas agregadas después de realizar el pedido")
        filas = []
        for e in extras:
            for m in e["movimientos"]:
                filas.append([f"{e['medida_mm']} mm ({e['perfil']}, {e['aleacion']})", f"Sale {m['de']}",
                              mxn(m["cobro_centavos"])])
        _, ultima = _tabla(ws, fila, ["Pieza", "De dónde sale", "Se cobra"], filas, {"Se cobra": PESOS})
        fila = ultima + 2

    nota = ws.cell(row=fila, column=1, value="La ganancia se recalcula sola si cambias un importe. "
                                             "Cada corte está en la pestaña «Hoja de corte».")
    nota.font = Font(name=FUENTE, size=9, italic=True, color=GRIS)
    _anchos(ws, [62, 18, 16])

    # ---------------------------------------------------------- Hoja de corte
    ws = libro.create_sheet("Hoja de corte")
    _titulo(ws, "Hoja de corte", subtitulo + " · Una fila por pieza, en el orden en que se corta", 12)
    hoja = hoja_de_corte(plan)
    columnas = list(hoja[0].keys())
    inicio, fin = _tabla(ws, 5, columnas, [list(f.values()) for f in hoja],
                         {"Medida (mm)": ENTERO}, banda_por=0)
    total = fin + 1
    ws.cell(row=total, column=1, value="Total").font = Font(name=FUENTE, bold=True)
    ws.cell(row=total, column=7, value=f"=COUNTA(F{inicio}:F{fin})").number_format = '0" piezas"'
    ws.cell(row=total, column=9, value=f"=SUM(I{inicio}:I{fin})").number_format = '#,##0" mm"'
    for c in range(1, len(columnas) + 1):
        celda = ws.cell(row=total, column=c)
        celda.fill, celda.border = _total, _borde
        celda.font = Font(name=FUENTE, bold=True)
    ws.freeze_panes = "A6"
    ws.auto_filter.ref = f"A5:{get_column_letter(len(columnas))}{fin}"
    _anchos(ws, [8, 10, 11, 13, 10, 8, 24, 16, 12, 15, 11, 11])
    ws.print_title_rows = "5:5"

    # ----------------------------------------------------------------- Barras
    ws = libro.create_sheet("Barras")
    _titulo(ws, "Barras usadas", subtitulo, 11)
    columnas = ["Barra", "Fuente", "Origen", "Perfil", "Aleación", "Largo (mm)", "Piezas (mm)", "Usado (mm)",
                "Pérdida por corte (mm)", "Sobrante (mm)", "Aprovechamiento"]
    filas = [[b.id_barra, b.fuente.id, b.fuente.origen, b.fuente.perfil, b.fuente.aleacion, b.fuente.longitud_mm,
              ", ".join(str(p.longitud_mm) for p in b.piezas), sum(p.longitud_mm for p in b.piezas),
              b.perdida_mm, b.sobrante_mm, None] for b in plan.barras]
    inicio, fin = _tabla(ws, 5, columnas, filas, {c: ENTERO for c in columnas[5:10]})
    for r in range(inicio, fin + 1):
        ws.cell(row=r, column=11, value=f"=IFERROR(H{r}/F{r},0)").number_format = "0.0%"
    total = fin + 1
    ws.cell(row=total, column=1, value="Total")
    for c in (6, 8, 9, 10):
        letra = get_column_letter(c)
        ws.cell(row=total, column=c, value=f"=SUM({letra}{inicio}:{letra}{fin})").number_format = ENTERO
    ws.cell(row=total, column=11, value=f"=IFERROR(H{total}/F{total},0)").number_format = "0.0%"
    for c in range(1, len(columnas) + 1):
        celda = ws.cell(row=total, column=c)
        celda.fill, celda.border, celda.font = _total, _borde, Font(name=FUENTE, bold=True)
    ws.freeze_panes = "A6"
    _anchos(ws, [8, 10, 11, 16, 11, 11, 32, 11, 13, 12, 15])

    # --------------------------------------------------------------- Sobrantes
    ws = libro.create_sheet("Sobrantes")
    _titulo(ws, "Sobrantes que se entregan al cliente", "El cliente paga las barras completas, así que los "
                                                        "sobrantes son suyos.", 5)
    filas = [[s["barra"], s["perfil"], s["aleacion"], s["largo_mm"]] for s in sobrantes]
    if filas:
        inicio, fin = _tabla(ws, 5, ["Barra", "Perfil", "Aleación", "Largo (mm)"], filas, {"Largo (mm)": ENTERO})
        ws.cell(row=fin + 1, column=3, value="Total").font = Font(name=FUENTE, bold=True)
        celda = ws.cell(row=fin + 1, column=4, value=f"=SUM(D{inicio}:D{fin})")
        celda.number_format, celda.font = '#,##0" mm"', Font(name=FUENTE, bold=True)
    else:
        ws["A5"] = "Este plan no deja sobrantes."
        ws["A5"].font = Font(name=FUENTE)
    _anchos(ws, [10, 18, 12, 14])

    # ---------------------------------------------------------------- Opciones
    ws = libro.create_sheet("Opciones")
    _titulo(ws, "Opciones que encontró el algoritmo", "Comparadas con la forma sencilla (primero las piezas más "
                                                       "largas, First Fit Decreasing)", 9)
    columnas = ["Plan", "Aptitud A", "Material C (MXN)", "Sobrantes F", "Tiempo T (s)", "Barras nuevas",
                "Retazos", "Cortes", "Ajustes"]

    def fila_de(nombre, p, apt):
        return [nombre, round(apt, 4), mxn(p.costo_centavos), p.sobrantes, segundos(p.tiempo_ms),
                p.barras_compradas, p.retazos_usados, p.cortes, p.ajustes]

    filas = [fila_de(f"Opción {n}" + (" (elegida)" if n == opcion else ""), e["individuo"].plan,
                     e["individuo"].aptitud) for n, e in enumerate(tres, start=1)]
    filas.append(fila_de("Forma sencilla", ffd, aptitud_ffd))
    _tabla(ws, 5, columnas, filas, {"Aptitud A": "0.0000", "Material C (MXN)": PESOS, "Tiempo T (s)": "0.0"})
    _anchos(ws, [20, 11, 16, 12, 13, 13, 10, 9, 9])

    # --------------------------------------------------------------- Evolución
    ws = libro.create_sheet("Evolución")
    _titulo(ws, "Evolución del algoritmo genético", "Mejor y promedio de la población en cada generación", 8)
    columnas = ["Generación", "Aptitud mejor", "Aptitud promedio", "Material mínimo (MXN)", "Sobrantes mínimos",
                "Tiempo mínimo (s)"]
    filas = [[h["generacion"], round(h["A_max"], 6), round(h["A_prom"], 6), mxn(h["C_min"]), h["F_min"],
              segundos(h["T_min"])] for h in resultado.historial]
    inicio, fin = _tabla(ws, 5, columnas, filas, {"Aptitud mejor": "0.0000", "Aptitud promedio": "0.0000",
                                                  "Material mínimo (MXN)": PESOS, "Tiempo mínimo (s)": "0.0"})
    ws.freeze_panes = "A6"
    _anchos(ws, [12, 14, 16, 20, 17, 16])
    grafica = LineChart()
    grafica.title = "Aptitud por generación"
    grafica.y_axis.title = "Aptitud A"
    grafica.x_axis.title = "Generación"
    grafica.add_data(Reference(ws, min_col=2, max_col=3, min_row=5, max_row=fin), titles_from_data=True)
    grafica.set_categories(Reference(ws, min_col=1, min_row=inicio, max_row=fin))
    for serie, color in zip(grafica.series, (AZUL, "9DC3E6")):
        serie.graphicalProperties.line.solidFill = color
        serie.graphicalProperties.line.width = 22000
        serie.smooth = False
    grafica.x_axis.tickLblSkip = 20
    grafica.x_axis.tickMarkSkip = 20
    grafica.y_axis.number_format = "0.00"
    grafica.x_axis.delete = False
    grafica.y_axis.delete = False
    grafica.roundedCorners = False
    grafica.legend.position = "b"
    grafica.legend.overlay = False
    grafica.title.overlay = False
    grafica.height, grafica.width = 9, 18
    ws.add_chart(grafica, "H5")

    # ----------------------------------------------------------- Configuración
    ws = libro.create_sheet("Configuración")
    fila = _titulo(ws, "Configuración y datos de la corrida", subtitulo, 2) + 1
    fila = _seccion(ws, fila, "Algoritmo genético")
    cfg = resultado.config
    for etiqueta, valor, formato in [
        ("Población (P)", cfg.poblacion, ENTERO), ("Generaciones (G)", cfg.generaciones, ENTERO),
        ("Probabilidad de cruce", cfg.p_cruce, "0.00"),
        ("Probabilidad de mutación por gen", resultado.p_mutacion_usada, "0.0000"),
        ("Semilla", cfg.semilla, "0"), ("Selección", cfg.seleccion, None),
        ("Evaluaciones", resultado.evaluaciones, ENTERO), ("Genes mutados", resultado.genes_mutados, ENTERO),
        ("Tiempo de cómputo (s)", round(resultado.tiempo_computo_s, 2), "0.00"),
    ]:
        _par(ws, fila, etiqueta, valor, formato)
        fila += 1
    fila = _seccion(ws, fila + 1, "Máquina")
    for etiqueta, valor, formato in [
        ("Pérdida por corte (mm)", problema.perdida_corte_mm, "0"),
        ("Tiempo de carga por barra (s)", segundos(problema.t_carga_ms), "0.0"),
        ("Tiempo por corte (s)", segundos(problema.t_corte_ms), "0.0"),
        ("Tiempo por ajuste (s)", segundos(problema.t_ajuste_ms), "0.0"),
        ("Tarifa de la máquina (MXN por hora)", mxn(problema.tarifa_maquina_centavos_h), PESOS),
    ]:
        _par(ws, fila, etiqueta, valor, formato)
        fila += 1
    _anchos(ws, [40, 18])

    for hoja in libro.worksheets:
        hoja.sheet_properties.tabColor = AZUL
        hoja.page_setup.orientation = "portrait" if hoja.title in ("Resumen", "Configuración", "Sobrantes") \
            else "landscape"
        hoja.page_setup.fitToWidth, hoja.page_setup.fitToHeight = 1, 0
        hoja.sheet_properties.pageSetUpPr.fitToPage = True
        hoja.print_options.horizontalCentered = True
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
