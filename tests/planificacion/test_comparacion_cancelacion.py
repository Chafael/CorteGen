"""Presupuestos comparables, frente físico exacto y cancelación sin pedidos parciales."""

import json
from dataclasses import replace

import pytest

from cortegen.interfaz.trabajo import TrabajoAG
from cortegen.planificacion.comparacion import (
    busqueda_aleatoria,
    enumerar_exacto,
    heuristica_determinista,
)
from cortegen.planificacion.constructor import decodificar, filas_desde_vector
from cortegen.planificacion.evolucion import ConfigAG, ejecutar_ag
from cortegen.planificacion.salidas import exportar_json
from cortegen.planificacion.verificacion import verificar_plan
from experimentos.protocolo_rectificado import escenarios_del_protocolo, variantes


def test_comparadores_reproducen_sus_planes_en_el_mismo_constructor(ejemplo_pdf):
    config = ConfigAG(8, 2)
    ag = ejecutar_ag(ejemplo_pdf, config)
    azar = busqueda_aleatoria(ejemplo_pdf, ag.evaluaciones, 42)
    assert azar == busqueda_aleatoria(ejemplo_pdf, ag.evaluaciones, 42)
    assert azar.evaluaciones == ag.evaluaciones == 24
    for r in (azar, heuristica_determinista(ejemplo_pdf)):
        for ind in r.archivo:
            assert decodificar(ejemplo_pdf, filas_desde_vector(ind.claves, 4)) == ind.plan
            verificar_plan(ejemplo_pdf, ind.plan)


def test_enumeracion_exacta_incluye_todas_las_opciones_en_instancia_pequena(ejemplo_pdf):
    e = replace(ejemplo_pdf, piezas=ejemplo_pdf.piezas[:2])
    exacto = enumerar_exacto(e, max_piezas=2)
    assert exacto.exhaustivo and exacto.nodos > exacto.evaluaciones > 0
    objetivos = {i.objetivos for i in exacto.archivo}
    ag = ejecutar_ag(e, ConfigAG(12, 8))
    from cortegen.dominancia import domina

    assert all(
        any(v == i.objetivos or domina(v, i.objetivos) for v in objetivos) for i in ag.archivo
    )
    for i in exacto.archivo:
        assert decodificar(e, filas_desde_vector(i.claves, 2)) == i.plan
    with pytest.raises(ValueError, match="no se certifica"):
        enumerar_exacto(e, max_nodos=1)


def test_cancelacion_retorna_generaciones_completas_y_archivo_reproducible(ejemplo_pdf):
    generacion = [0]
    r = ejecutar_ag(
        ejemplo_pdf,
        ConfigAG(8, 200),
        al_avanzar=lambda g, t: generacion.__setitem__(0, g),
        debe_cancelar=lambda: generacion[0] >= 2,
    )
    assert r.motivo_parada.startswith("cancelado")
    assert len(r.historial) == 3 and r.evaluaciones == 24
    completo = ejecutar_ag(ejemplo_pdf, ConfigAG(8, 2))
    assert r.archivo == completo.archivo and r.historial == completo.historial
    for i in r.archivo:
        verificar_plan(ejemplo_pdf, i.plan)
    assert json.loads(exportar_json(r, r.pesos_historial))["generaciones_completadas"] == 2


def test_trabajo_cancelable_conserva_escenario_inmutable(ejemplo_pdf):
    t = TrabajoAG(ejemplo_pdf, ConfigAG(12, 200), ("0.5", "0.3", "0.2"), "firma")
    t.cancelar()
    t.iniciar()
    assert t.esperar(10)
    estado = t.estado()
    assert estado["error"] is None and estado["resultado"].evaluaciones == 12
    assert estado["resultado"].escenario == ejemplo_pdf
    assert estado["resultado"].motivo_parada.startswith("cancelado")


def test_protocolo_cubre_seis_familias_y_sensibilidades_independientes():
    escenarios = escenarios_del_protocolo()
    assert len(escenarios) == 6
    e = escenarios[0]
    cambios = list(variantes(e, True))
    assert len(cambios) == 11
    assert any(
        etiqueta == "prioridad_costo" and str(pesos[0]) == "0.7" for etiqueta, _, pesos in cambios
    )
    for _, escenario, _ in cambios:
        for ind in heuristica_determinista(escenario).archivo:
            verificar_plan(escenario, ind.plan)
    assert e == escenarios[0]
