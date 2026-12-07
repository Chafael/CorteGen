"""La variedad debe existir en las entradas, las decisiones y las salidas del AG."""

import json
import random
from dataclasses import replace
from pathlib import Path

import pytest

from cortegen.planificacion.compatibilidad import material_compatible
from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.entrada_json import cargar_escenario
from cortegen.planificacion.evolucion import ConfigAG, ejecutar_ag
from cortegen.planificacion.pedidos import generar_pedidos
from cortegen.planificacion.salidas import hoja_corte
from cortegen.planificacion.verificacion import verificar_plan
from scripts.generar_catalogo_variado import construir_catalogo

DATOS = Path(__file__).resolve().parents[2] / "datos/planificacion"


@pytest.fixture
def variado():
    return cargar_escenario(DATOS / "catalogo_variado.json")


def test_variedad_documentada_no_elimina_catalogo_anterior(variado):
    base = cargar_escenario(DATOS / "catalogo_base.json")
    assert len(variado.materiales) == 7
    assert len({m.aleacion for m in variado.materiales}) == 5
    assert set(base.perfiles) <= set(variado.perfiles)
    assert set(base.ofertas) <= set(variado.ofertas)
    assert set(base.inventario) <= set(variado.inventario)
    assert (
        len(variado.perfiles) == 20
        and len(variado.ofertas) == 132
        and len(variado.inventario) == 46
    )
    assert {p.material_id for p in variado.piezas} == {m.id for m in variado.materiales}
    assert {f.material_id for f in variado.ofertas} == {m.id for m in variado.materiales}
    assert {f.material_id for f in variado.inventario} == {m.id for m in variado.materiales}
    assert all(m.fuentes for m in variado.materiales)
    assert json.loads((DATOS / "catalogo_variado.json").read_text()) == construir_catalogo()


def test_matriz_de_sustitucion_y_matriz_de_corte_tienen_significados_distintos(variado):
    materiales = {m.id for m in variado.materiales}
    assert sum(material_compatible(variado, r, d) for r in materiales for d in materiales) == 7
    assert all(c.materiales_compatibles == materiales for c in variado.configuraciones)
    # La aplicación a aluminio permite cortar ambos; no autoriza entregar T6 por T5.
    assert not material_compatible(variado, "6063-T5", "6063-T6")
    assert not material_compatible(variado, "6063-T6", "6063-T5")


def test_ag_atiende_pedidos_con_todos_los_materiales_sin_cambiarlos(variado):
    r = ejecutar_ag(variado, ConfigAG(12, 3))
    assert r.evaluaciones == 48
    for ind in r.archivo:
        verificar_plan(variado, ind.plan)
        filas = hoja_corte(variado, ind.plan)
        assert len(filas) == 18
        assert len({f["material_utilizado"] for f in filas}) == 7
        assert all(f["material_requerido"] == f["material_utilizado"] for f in filas)
    pedidos = generar_pedidos(variado, 20, 42)
    assert len({p["material"] for p in pedidos}) > 1


def test_el_ag_no_compra_otro_temple_aunque_cueste_menos(variado):
    t5 = next(f for f in variado.ofertas if f.perfil_id == "G01" and f.material_id == "6063-T5")
    t6 = next(f for f in variado.ofertas if f.perfil_id == "G01" and f.material_id == "6063-T6")
    pieza = replace(variado.piezas[0], perfil_id="G01", material_id="6063-T5", longitud_cmm=100000)
    e = replace(
        variado,
        piezas=(pieza,),
        inventario=(),
        ofertas=(replace(t5, precio_centavos=10000), replace(t6, precio_centavos=1)),
    )
    rng = random.Random(42)
    for _ in range(20):
        plan = decodificar(e, (tuple(rng.random() for _ in range(4)),))
        assert plan.barras[0].fuente_id == t5.id
