import io

from openpyxl import load_workbook

from cortegen.aptitud import aptitud
from cortegen.excel import excel_pedido
from cortegen.modelo import crear_problema_simple
from cortegen.nsga2 import ConfigAG, ejecutar_ag
from cortegen.referencias import first_fit_decreasing
from cortegen.resultados import hoja_de_corte, seleccionar_tres


def test_excel_del_pedido_tiene_todas_las_hojas_y_formulas():
    problema = crear_problema_simple([(1500, 2), (2000, 1), (980, 2)], [("B6", 6000, 600.0)])
    resultado = ejecutar_ag(problema, ConfigAG(10, 5, 0.8, None, 1))
    tres = seleccionar_tres(resultado.poblacion)
    plan = tres[0]["individuo"].plan
    ffd = first_fit_decreasing(problema)
    datos = excel_pedido(problema, plan, resultado, tres, ffd, aptitud(ffd.objetivos, resultado.referencias),
                         "Cliente de prueba", 1, "04/12/2026 10:00", 1)
    libro = load_workbook(io.BytesIO(datos))
    assert libro.sheetnames == ["Resumen", "Hoja de corte", "Barras", "Sobrantes", "Opciones", "Evolución",
                                "Configuración"]
    hoja = libro["Hoja de corte"]
    filas = [f for f in hoja.iter_rows(min_row=6, values_only=True) if isinstance(f[0], int)]
    assert len(filas) == len(hoja_de_corte(plan)) == len(problema.piezas)
    formulas = [c.value for c in libro["Resumen"]["B"] if isinstance(c.value, str) and c.value.startswith("=")]
    assert len(formulas) == 1
    assert len(libro["Evolución"]._charts) == 1
