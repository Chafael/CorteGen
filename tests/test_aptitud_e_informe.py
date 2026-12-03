"""Función de aptitud, rangos e informe económico."""
import itertools
import random

import pytest

from cortegen.aptitud import aptitud, rangos, referencias_aptitud
from cortegen.dominancia import domina
from cortegen.modelo import crear_problema, crear_problema_simple
from cortegen.pedidos import cargar_datos, problema_de_escenario
from cortegen.plan import construir_plan, informe_economico
from cortegen.referencias import first_fit_decreasing


def test_formula_de_aptitud():
    assert aptitud((100, 2, 50), (100, 2, 50)) == pytest.approx(1 / 8)
    assert aptitud((0, 0, 0), (100, 2, 50)) == 1
    assert aptitud((50, 1, 25), (100, 2, 50)) == pytest.approx((1 / 1.5) ** 3)


def test_la_aptitud_respeta_la_dominancia():
    rng = random.Random(0)
    puntos = [(rng.randint(0, 20), rng.randint(0, 5), rng.randint(1, 20)) for _ in range(60)]
    referencias = (10, 2, 10)
    for a, b in itertools.permutations(puntos, 2):
        if domina(a, b):
            assert aptitud(a, referencias) > aptitud(b, referencias)


def test_referencias_salen_de_ffd_y_evitan_el_cero():
    p = crear_problema_simple([(2400, 2), (1000, 2)], [("B6000", 6000, 600)])
    assert referencias_aptitud(p) == first_fit_decreasing(p).objetivos
    # Todo sale de un retazo: FFD cuesta $0, así que la referencia de costo es la barra comercial más barata.
    p = crear_problema([("6063-T5", 1)], [("B6", "T", "6063-T5", 6000, 600)], [("R1", "T", "6063-T5", 1000, 1)],
                       [("A", "T", 700, 1, "6063-T5", 90)])
    assert referencias_aptitud(p)[0] == 60000


def test_rangos_cubren_todas_las_variables():
    datos = cargar_datos()
    p = problema_de_escenario(datos["escenarios"][0], datos["parametros"])
    nombres = [r["Variable"] for r in rangos(p)]
    assert len(nombres) == 8 and nombres[0].startswith("p_i") and nombres[-1].startswith("A")


def test_informe_economico():
    p = crear_problema(
        [("6063-T5", 1)], [("B6", "T", "6063-T5", 6000, 600)], [],
        [("A", "T", 2400, 1, "6063-T5", 290), ("B", "T", 2400, 1, "6063-T5", 300)],
        tarifa_maquina_mxn_h=360,
    )
    plan = construir_plan(p, [(p.fuentes[0], [0, 1])])
    informe = informe_economico(p, plan)
    assert informe["ingreso_por_cliente"] == {"A": 29000, "B": 30000}
    assert informe["material"] == 60000
    assert informe["maquinaria"] == 700  # 70 s a $360 por hora = $7.00
    assert informe["utilidad"] == 59000 - 60000 - 700
