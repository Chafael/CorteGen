"""Equivalencia de consultas, aislamiento de caché y límites de las autorizaciones."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from cortegen.planificacion.catalogos import CompatibilidadMaterial
from cortegen.planificacion.compatibilidad import material_compatible
from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.entrada_json import cargar_escenario, escenario_desde_dict
from cortegen.planificacion.evaluacion import evaluar
from cortegen.planificacion.evolucion import ConfigAG, ejecutar_ag
from cortegen.planificacion.preparacion import preparar_escenario
from cortegen.planificacion.reglas import configuraciones_factibles, fuente_factible
from cortegen.planificacion.salidas import escenario_a_dict, hoja_corte
from scripts.generar_ejemplo_sustituciones import construir_ejemplo

DATOS = Path(__file__).resolve().parents[2] / "datos/planificacion"


def test_consultas_preparadas_equivalen_a_las_reglas_completas(ejemplo_pdf):
    c = preparar_escenario(ejemplo_pdf)
    for p in ejemplo_pdf.piezas:
        for f in ejemplo_pdf.inventario + ejemplo_pdf.ofertas:
            for restante in (
                p.longitud_cmm - 1,
                p.longitud_cmm,
                p.longitud_cmm + 199,
                p.longitud_cmm + 200,
                p.longitud_cmm + 299,
                p.longitud_cmm + 300,
                f.longitud_cmm,
            ):
                assert c.fuente_factible(p, f, restante) == fuente_factible(
                    ejemplo_pdf, p, f, restante
                )
                assert c.configuraciones(
                    p.id, f.material_id, restante
                ) == configuraciones_factibles(ejemplo_pdf, p, f.perfil_id, restante, f.material_id)
    assert c.configuraciones.cache_info().maxsize == 16384
    assert c.configuraciones.cache_info().hits > 0
    with pytest.raises(ValueError, match="otro escenario"):
        decodificar(replace(ejemplo_pdf, inventario=()), ((0.1,) * 4,) * 4, contexto=c)
    assert preparar_escenario(ejemplo_pdf) is not c


def test_escenario_se_valida_una_vez_y_salidas_se_reproducen(monkeypatch, ejemplo_pdf):
    from cortegen.planificacion import evolucion, preparacion

    validar = preparacion.validar_escenario
    verificar = evolucion.verificar_plan
    validaciones = []
    planes = []

    def validar_contando(escenario):
        validaciones.append(escenario)
        return validar(escenario)

    def verificar_contando(escenario, plan, **kwargs):
        planes.append(plan)
        return verificar(escenario, plan, **kwargs)

    monkeypatch.setattr(preparacion, "validar_escenario", validar_contando)
    monkeypatch.setattr(evolucion, "verificar_plan", verificar_contando)
    r = ejecutar_ag(ejemplo_pdf, ConfigAG(8, 3))
    assert len(validaciones) == 1
    assert {i.plan for i in r.poblacion + r.archivo} <= set(planes)
    assert r.evaluaciones == 32
    adulterado = replace(r.archivo[0].plan, eventos=r.archivo[0].plan.eventos[:-1])
    with pytest.raises(ValueError):
        evaluar(ejemplo_pdf, adulterado)


@pytest.fixture
def ejemplo():
    return cargar_escenario(DATOS / "ejemplo_sustituciones.json")


def test_reglas_academicas_no_se_presentan_como_fuentes_oficiales(ejemplo):
    assert len(ejemplo.compatibilidad_materiales) == 5
    assert all(
        r.tipo == "supuesto_academico" and not r.fuentes and r.autorizacion and r.pedidos
        for r in ejemplo.compatibilidad_materiales
    )
    assert json.loads((DATOS / "ejemplo_sustituciones.json").read_text()) == construir_ejemplo()
    assert escenario_desde_dict(escenario_a_dict(ejemplo)) == ejemplo
    for r in ejemplo.compatibilidad_materiales:
        assert material_compatible(ejemplo, r.requerido_id, r.disponible_id, "PED-01")
        assert not material_compatible(ejemplo, r.requerido_id, r.disponible_id, "PEDIDO-AJENO")
        assert not material_compatible(ejemplo, r.requerido_id, r.disponible_id)
    assert not material_compatible(ejemplo, "6063-T6", "6060-T5", "PED-01")
    assert not material_compatible(ejemplo, "6061-T6", "6082-T6", "PED-01")
    base = cargar_escenario(DATOS / "catalogo_variado.json")
    assert not material_compatible(base, "6063-T5", "6063-T6", "PED-01")


def test_sustituciones_aparecen_en_planes_con_su_autorizacion(ejemplo):
    r = ejecutar_ag(ejemplo, ConfigAG(20, 10))
    cambios = [f for i in r.archivo for f in hoja_corte(ejemplo, i.plan) if f["sustitucion"]]
    assert cambios
    assert all(
        f["tipo_autorizacion"] == "supuesto_academico"
        and f["autorizacion"].startswith("AC-EJEMPLO")
        and not f["fuentes_sustitucion"]
        for f in cambios
    )
    # Las reglas compiladas tienen el mismo alcance que la consulta pública.
    c = preparar_escenario(ejemplo)
    for p in ejemplo.piezas:
        for f in ejemplo.inventario + ejemplo.ofertas:
            assert c.fuente_factible(p, f, f.longitud_cmm) == fuente_factible(ejemplo, p, f)


def test_un_remanente_no_transfiere_autorizacion_a_otro_pedido(ejemplo):
    p = replace(
        ejemplo.piezas[0],
        perfil_id="G01",
        material_id="6063-T5",
        longitud_cmm=100000,
        pedido_id="PED-01",
    )
    ajena = replace(p, id="AJENA", pedido_id="PEDIDO-AJENO", cliente_id="OTRO")
    e = replace(ejemplo, piezas=(p, ajena))
    f = next(f for f in e.ofertas if f.perfil_id == "G01" and f.material_id == "6063-T6")
    c = preparar_escenario(e)
    assert c.fuente_factible(p, f, 150000)
    assert not c.fuente_factible(ajena, f, 150000)


@pytest.mark.parametrize(
    "cambio", [{"pedidos": frozenset()}, {"autorizacion": ""}, {"tipo": "calidad_superior"}]
)
def test_supuesto_sin_alcance_o_aceptacion_es_rechazado(cambio):
    campos = dict(
        requerido_id="6063-T5",
        disponible_id="6063-T6",
        fundamento="Cliente ficticio del ejemplo",
        fuentes=frozenset(),
        tipo="supuesto_academico",
        pedidos=frozenset({"PED-01"}),
        autorizacion="AC-01",
    )
    campos.update(cambio)
    with pytest.raises(ValueError):
        CompatibilidadMaterial(**campos)
