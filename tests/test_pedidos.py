"""Escenarios incluidos y generación aleatoria de pedidos."""
import pytest

from cortegen.modelo import ErrorDeValidacion, crear_problema
from cortegen.pedidos import cargar_datos, generar_pedido, problema_de_escenario, tuplas_de_escenario


def test_todos_los_escenarios_son_validos():
    datos = cargar_datos()
    for escenario in datos["escenarios"]:
        assert problema_de_escenario(escenario, datos["parametros"]).n > 0


def test_pedido_aleatorio_respeta_el_catalogo_y_la_semilla():
    escenario = tuplas_de_escenario(cargar_datos()["escenarios"][0])
    argumentos = (escenario["materiales"], escenario["catalogo"], 6, 300, 2500, 1, 5, 2, 120, 7, 3)
    pedido = generar_pedido(*argumentos)
    assert pedido == generar_pedido(*argumentos)
    assert len(pedido) == 6
    crear_problema(escenario["materiales"], escenario["catalogo"], escenario["inventario"], pedido)


def test_pedido_aleatorio_imposible():
    escenario = tuplas_de_escenario(cargar_datos()["escenarios"][0])
    with pytest.raises(ErrorDeValidacion):
        generar_pedido(escenario["materiales"], escenario["catalogo"], 50, 7000, 7010, 1, 2, 1, 120, 1, 3)
