import io
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from openpyxl import load_workbook

from cortegen.interfaz.graficas import figura_plan, html_plan_3d
from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.entrada_json import (
    documento_desde_json,
    escenario_desde_dict,
)
from cortegen.planificacion.evolucion import PESOS_BASE, ConfigAG, ejecutar_ag
from cortegen.planificacion.pedidos import (
    construir_lote,
    expandir_lineas,
    generar_pedidos,
    lineas_del_escenario,
)
from cortegen.planificacion.salidas import (
    cotizacion,
    csv_filas,
    escenario_a_dict,
    exportar_excel,
    exportar_json,
    hoja_corte,
    repartir_centavos,
    tabla_barras,
    tabla_eventos,
)


def test_lineas_se_expanden_sin_perder_pedido_ni_precio(ejemplo_pdf):
    filas = lineas_del_escenario(ejemplo_pdf)
    filas[0]["cantidad"] = 3
    lote = construir_lote(ejemplo_pdf, filas)
    assert len(lote.piezas) == 6 and len({p.id for p in lote.piezas}) == 6
    assert all(p.pedido_id == "A" and p.cliente_id == "CLI-A" for p in lote.piezas[:3])
    assert len({f["pedido"] for f in generar_pedidos(ejemplo_pdf, 4, 7)}) == 4
    assert generar_pedidos(ejemplo_pdf, 4, 7) == generar_pedidos(ejemplo_pdf, 4, 7)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("cantidad", 0),
        ("cantidad", 1.5),
        ("cantidad", True),
        ("longitud_mm", 1.001),
        ("precio_venta_mxn", -0.1),
        ("cliente", ""),
    ],
)
def test_lineas_invalidas_no_llegan_al_ag(ejemplo_pdf, campo, valor):
    filas = lineas_del_escenario(ejemplo_pdf)
    filas[0][campo] = valor
    with pytest.raises(ValueError):
        expandir_lineas(filas)


def test_exportar_reimportar_conserva_datos_y_unidades(ejemplo_pdf):
    assert (
        escenario_desde_dict(documento_desde_json(json.dumps(escenario_a_dict(ejemplo_pdf))))
        == ejemplo_pdf
    )


def test_cotizacion_reparte_centavos_por_pedido_y_no_duplica_barras(ejemplo_pdf, claves_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=tuple(replace(p, precio_venta_centavos=12500) for p in ejemplo_pdf.piezas),
    )
    plan = decodificar(e, claves_pdf)
    cuenta = cotizacion(e, plan)
    por_pedido = {f["pedido"]: f for f in cuenta["pedidos"]}
    assert por_pedido["A"]["compra_centavos"] == 4674
    assert por_pedido["B"]["compra_centavos"] == 9326
    assert cuenta["compra_centavos"] == 14000 and cuenta["operacion_centavos"] == 1475
    assert cuenta["resultado_centavos"] == 34525
    assert sum(f["operacion_centavos"] for f in cuenta["pedidos"]) == 1475
    assert repartir_centavos(1, {"B": 1, "A": 1}) == {"B": 0, "A": 1}


def test_hoja_y_graficas_respetan_kerf_por_corte_y_orden_global(ejemplo_pdf, claves_pdf):
    plan = decodificar(ejemplo_pdf, claves_pdf)
    filas = hoja_corte(ejemplo_pdf, plan)
    assert [f["kerf_mm"] for f in filas] == [2, 2, 3, 2]
    assert sum(e["duracion_s"] for e in tabla_eventos(ejemplo_pdf, plan)) == pytest.approx(177.001)
    assert sum(b["compra_mxn"] for b in tabla_barras(ejemplo_pdf, plan)) == 140
    assert len(figura_plan(ejemplo_pdf, plan).data) > 4
    html = html_plan_3d(ejemplo_pdf, plan, "Estudio")
    assert '"perdida": 3.0' in html and '"perdida": 2.0' in html
    assert "pz.perdida ?? K" in html
    assert "modelo_rectificado" in html


def test_descargas_contienen_planes_y_datos_reproducibles(ejemplo_pdf):
    r = ejecutar_ag(ejemplo_pdf, ConfigAG(poblacion=8, generaciones=2))
    salida = json.loads(exportar_json(r, PESOS_BASE))
    assert salida["evaluaciones"] == 24 and len(salida["archivo"]) == len(r.archivo)
    assert escenario_desde_dict(salida["escenario"]) == ejemplo_pdf
    assert all("plan" in i and "claves" in i for i in salida["archivo"])
    wb = load_workbook(io.BytesIO(exportar_excel(r, PESOS_BASE)))
    assert {
        "Alternativas",
        "1 Cortes",
        "1 Eventos",
        "1 Cotizacion",
        "Evolucion",
        "Reproduccion",
    } <= set(wb.sheetnames)
    assert wb["1 Cortes"].max_row == 5
    assert b"'=2+2" in csv_filas([{"pedido": "=2+2", "importe": 1}])


def test_consola_reproduce_el_archivo_exportado(ejemplo_pdf, tmp_path):
    resultado = ejecutar_ag(ejemplo_pdf, ConfigAG(poblacion=5, generaciones=2))
    ruta = tmp_path / "ejecucion.json"
    ruta.write_bytes(exportar_json(resultado, PESOS_BASE))
    proceso = subprocess.run(
        [sys.executable, "-m", "cortegen.planificacion", str(ruta), "--optimizar"],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=True,
    )
    nuevo = json.loads(proceso.stdout)
    anterior = json.loads(ruta.read_bytes())
    assert nuevo["archivo"] == anterior["archivo"]
    assert nuevo["evaluaciones"] == 15
