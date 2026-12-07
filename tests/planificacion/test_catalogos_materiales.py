"""Regresión de las omisiones: identidad de material y fichas que sí filtran planes."""

import io
import json
from dataclasses import replace
from pathlib import Path

import pytest
from openpyxl import load_workbook

from cortegen.planificacion.catalogos import CompatibilidadMaterial, Material
from cortegen.planificacion.compatibilidad import material_compatible
from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.entrada_json import cargar_escenario, escenario_desde_dict
from cortegen.planificacion.evolucion import PESOS_BASE, ConfigAG, ejecutar_ag
from cortegen.planificacion.pedidos import construir_lote, lineas_del_escenario
from cortegen.planificacion.reglas import fuente_factible, validar_escenario
from cortegen.planificacion.salidas import (
    escenario_a_dict,
    exportar_excel,
    exportar_json,
    hoja_corte,
    tabla_barras,
    tabla_eventos,
)
from cortegen.planificacion.verificacion import verificar_plan


@pytest.fixture
def base():
    return cargar_escenario(
        Path(__file__).resolve().parents[2] / "datos/planificacion/catalogo_base.json"
    )


def test_catalogos_restaurados_y_procedencia_sobreviven_exportacion(base):
    assert len(base.perfiles) == 16 and len(base.discos) == 5 and len(base.materiales) == 1
    assert base.materiales[0].aleacion == "6061" and base.materiales[0].temple == "T6"
    rectangular = next(p for p in base.perfiles if p.id == "P10")
    assert rectangular.seccion == "rectangular" and str(rectangular.ancho_mm) == "50.8"
    assert rectangular.referencia == "22272"
    doc = escenario_a_dict(base)
    assert doc["schema_version"] == "1.1"
    assert escenario_desde_dict(json.loads(json.dumps(doc))) == base
    r = ejecutar_ag(base, ConfigAG(6, 1))
    salida = json.loads(exportar_json(r, PESOS_BASE))
    assert len(salida["escenario"]["procedencia"]["fuentes"]) == len(base.procedencia.fuentes)
    assert all(
        f["aleacion"] == "6061" and f["temple"] == "T6" for f in hoja_corte(base, r.archivo[0].plan)
    )
    assert all(b["material"] == "6061-T6" for b in tabla_barras(base, r.archivo[0].plan))
    wb = load_workbook(io.BytesIO(exportar_excel(r, PESOS_BASE)))
    assert {"Materiales", "Fuentes documentales", "Procedencia"} <= set(wb.sheetnames)


def test_mismo_perfil_distinto_temple_no_es_compatible_ni_entrega_exacta(base):
    otro = Material("6061-T4", "6061", "T4")
    e = replace(base, materiales=base.materiales + (otro,))
    fuente = replace(e.ofertas[0], material_id=otro.id)
    pieza = replace(e.piezas[0], perfil_id=fuente.perfil_id, longitud_cmm=fuente.longitud_cmm)
    assert not fuente_factible(e, pieza, fuente)
    assert material_compatible(e, "6061-T6", "6061-T6")
    assert not material_compatible(e, "6061-T6", "6061-T4")
    filas = lineas_del_escenario(e)
    filas[0]["material"] = "6061-T4"
    with pytest.raises(ValueError, match="cobertura comercial"):
        construir_lote(e, filas)


def test_sustituciones_son_direccionales_con_fuente_y_fundamento(base):
    # Regla artificial para probar el mecanismo; no es equivalencia industrial.
    otro = Material("6061-T4", "6061", "T4")
    regla = CompatibilidadMaterial(
        otro.id, "6061-T6", "Hipótesis de prueba, no regla de manufactura", frozenset({"S01"})
    )
    e = replace(base, materiales=base.materiales + (otro,), compatibilidad_materiales=(regla,))
    validar_escenario(e)
    assert material_compatible(e, otro.id, "6061-T6")
    assert not material_compatible(e, "6061-T6", otro.id)
    with pytest.raises(ValueError, match="fuentes"):
        CompatibilidadMaterial(otro.id, "6061-T6", "Sin fundamento documental", frozenset())
    with pytest.raises(ValueError, match="fuentes documentales"):
        validar_escenario(
            replace(e, compatibilidad_materiales=(replace(regla, fuentes=frozenset({"NO"})),))
        )


@pytest.mark.parametrize("cambio", ["altura", "rpm", "eje", "kerf", "fuente", "material"])
def test_importaciones_no_pueden_conservar_matriz_incompatible(base, cambio):
    doc = escenario_a_dict(base)
    if cambio == "altura":
        doc["perfiles"][5]["altura_mm"] = "10000"
        doc["perfiles"][5]["ancho_mm"] = "10000"
    if cambio == "rpm":
        doc["configuraciones"][0]["rpm"] = 99999
    if cambio == "eje":
        doc["discos"][0]["eje_mm"] = "30"
    if cambio == "kerf":
        doc["configuraciones"][0]["kerf_mm"] = "8"
    if cambio == "fuente":
        doc["perfiles"][0]["fuentes"] = ["NO"]
    if cambio == "material":
        doc["ofertas"][0]["material_id"] = "NO"
    with pytest.raises(ValueError):
        escenario_desde_dict(doc)


def test_cambiar_material_de_fuente_invalida_plan_ya_construido(base):
    plan = decodificar(base, ((0.1, 0.1, 0.1, 0.1),) * len(base.piezas))
    usadas = {b.fuente_id for b in plan.barras}
    e = replace(
        base,
        materiales=base.materiales + (Material("6061-T4", "6061", "T4"),),
        inventario=tuple(
            replace(f, material_id="6061-T4") if f.id in usadas else f for f in base.inventario
        ),
    )
    with pytest.raises(ValueError):
        verificar_plan(e, plan)


def test_eventos_explican_cambios_de_disco_y_medida(ejemplo_pdf, claves_pdf):
    plan = decodificar(ejemplo_pdf, claves_pdf)
    filas = tabla_eventos(ejemplo_pdf, plan)
    ajustes = [f for f in filas if f["evento"] == "ajuste"]
    assert ajustes and ajustes[0]["medida_antes_mm"] is None
    assert ajustes[0]["medida_despues_mm"] == 1200
    assert all(f["medida_antes_mm"] != f["medida_despues_mm"] for f in ajustes)
    assert sum(f["duracion_s"] for f in filas) == pytest.approx(177.001)
    verificar_plan(ejemplo_pdf, plan)


def test_cambio_documental_registra_disco_instalado_antes_y_despues(base):
    claves = tuple((0.1, 0.1, 0.1, 3.5 / 11) for _ in base.piezas)
    plan = decodificar(base, claves)
    cambios = [e for e in plan.eventos if e.tipo.value == "cambio_disco"]
    assert cambios
    assert cambios[0].disco_antes == "H03" and cambios[0].disco_despues == "H04"
    verificar_plan(base, plan)
