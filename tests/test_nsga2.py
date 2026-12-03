"""Componentes del algoritmo genético y comportamiento de la ejecución completa."""
import random

import pytest

from cortegen.dominancia import distancia_de_diversidad, domina, ordenar_por_frentes
from cortegen.modelo import ErrorDeValidacion, crear_problema_simple
from cortegen.nsga2 import ConfigAG, cruce_uniforme, ejecutar_ag, mutar
from cortegen.pedidos import cargar_datos, problema_de_escenario
from cortegen.plan import firma_fisica, verificar_plan
from cortegen.referencias import frente_exacto
from cortegen.resultados import seleccionar_tres

CATALOGO = [("B4000", 4000, 400), ("B6000", 6000, 600)]
OCHO = [(2400, 2), (2000, 2), (1000, 2), (500, 2)]


def test_dominancia():
    assert domina((1, 2, 3), (1, 2, 4))
    assert not domina((1, 2, 3), (1, 2, 3))
    assert not domina((1, 5, 3), (2, 2, 3))


def test_frentes():
    objetivos = [(1, 5), (2, 2), (5, 1), (3, 3), (6, 6), (2, 2)]
    assert [sorted(f) for f in ordenar_por_frentes(objetivos)] == [[0, 1, 2, 5], [3], [4]]


def test_distancia_de_diversidad():
    objetivos = [(0, 10, 7), (5, 5, 7), (10, 0, 7)]  # el tercer objetivo es constante
    distancia = distancia_de_diversidad(objetivos, [0, 1, 2])
    assert distancia[0] == distancia[2] == float("inf")
    assert distancia[1] == pytest.approx(2.0)


def test_cruce_conserva_posiciones():
    a, b = [0.1] * 16, [0.9] * 16
    hijo1, hijo2 = cruce_uniforme(a, b, random.Random(3))
    assert all({x, y} == {0.1, 0.9} for x, y in zip(hijo1, hijo2))


def test_mutacion_mantiene_el_dominio():
    claves = [0.5] * 400
    cambiados = mutar(claves, 0.1, random.Random(5))
    assert cambiados == sum(1 for c in claves if c != 0.5)
    assert all(0 <= c < 1 for c in claves)


def test_configuracion_invalida():
    for config in (ConfigAG(poblacion=2), ConfigAG(generaciones=-1), ConfigAG(p_cruce=1.5),
                   ConfigAG(semilla=-1), ConfigAG(seleccion="otra")):
        with pytest.raises(ErrorDeValidacion):
            config.validar()


@pytest.mark.parametrize("seleccion", ["dominancia", "aptitud"])
def test_presupuesto_poblacion_y_validez(seleccion):
    datos = cargar_datos()
    problema = problema_de_escenario(datos["escenarios"][0], datos["parametros"])
    resultado = ejecutar_ag(problema, ConfigAG(poblacion=21, generaciones=15, semilla=1, seleccion=seleccion))
    assert resultado.evaluaciones == 21 * 16          # P*(G+1), también con población impar
    assert len(resultado.poblacion) == 21
    assert len(resultado.historial) == 16 and len(resultado.instantaneas) == 16
    assert resultado.p_mutacion_usada == pytest.approx(1 / (4 * problema.n))
    for individuo in resultado.poblacion:
        chequeo = verificar_plan(problema, individuo.plan)
        assert all(v for k, v in chequeo.items() if k.endswith("_ok"))
        assert all(0 <= c < 1 for c in individuo.claves) and len(individuo.claves) == 4 * problema.n


def test_misma_semilla_misma_ejecucion():
    problema = crear_problema_simple(OCHO, CATALOGO)
    a = ejecutar_ag(problema, ConfigAG(poblacion=20, generaciones=20, semilla=7))
    b = ejecutar_ag(problema, ConfigAG(poblacion=20, generaciones=20, semilla=7))
    assert [i.claves for i in a.poblacion] == [i.claves for i in b.poblacion]
    assert a.historial == b.historial


@pytest.mark.parametrize("seleccion", ["dominancia", "aptitud"])
def test_la_mejor_aptitud_nunca_empeora(seleccion):
    datos = cargar_datos()
    problema = problema_de_escenario(datos["escenarios"][0], datos["parametros"])
    resultado = ejecutar_ag(problema, ConfigAG(poblacion=30, generaciones=40, semilla=2, seleccion=seleccion))
    mejores = [h["A_max"] for h in resultado.historial]
    assert all(despues >= antes for antes, despues in zip(mejores, mejores[1:]))
    assert mejores[-1] > mejores[0]


def test_recupera_el_frente_exacto_de_ocho_piezas():
    problema = crear_problema_simple(OCHO, CATALOGO)
    resultado = ejecutar_ag(problema, ConfigAG(semilla=42))
    assert resultado.frente_archivo == frente_exacto(problema)


def test_seleccion_de_tres_individuos():
    problema = crear_problema_simple(OCHO, CATALOGO)
    resultado = ejecutar_ag(problema, ConfigAG(semilla=42))
    tres = seleccionar_tres(resultado.poblacion)
    assert len(tres) == 3
    assert tres[0]["individuo"].aptitud == max(i.aptitud for i in resultado.poblacion)
    distintos = [firma_fisica(e["individuo"].plan) for e in tres if not e["repetido"]]
    assert len(distintos) == len(set(distintos))


def test_pedido_grande():
    """150 piezas: el algoritmo termina y todos los planes son válidos."""
    problema = crear_problema_simple([(2100, 30), (1450, 40), (980, 30), (760, 30), (540, 20)], CATALOGO)
    resultado = ejecutar_ag(problema, ConfigAG(poblacion=20, generaciones=10, semilla=3))
    for individuo in resultado.poblacion:
        assert all(v for k, v in verificar_plan(problema, individuo.plan).items() if k.endswith("_ok"))
