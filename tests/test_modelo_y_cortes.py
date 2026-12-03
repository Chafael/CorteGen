"""Validaciones de entrada, compatibilidad de material y casos de borde de la regla de corte."""
import pytest

from cortegen.modelo import ErrorDeValidacion, cabe, compatible, crear_problema, crear_problema_simple
from cortegen.plan import secuenciar

CATALOGO = [("B4000", 4000, 400), ("B6000", 6000, 600)]
MAT = [("6063-T5", 1), ("6061-T6", 2)]
TUB = "Tubular 1 in"


def test_expande_y_consolida_el_pedido():
    problema = crear_problema_simple([(1800, 2), (900, 1), (1800, 1)], CATALOGO)
    assert [p.longitud_mm for p in problema.piezas] == [1800, 1800, 1800, 900]
    assert [p.id_pieza for p in problema.piezas] == ["P1", "P2", "P3", "P4"]


def test_renglones_de_clientes_distintos_no_se_consolidan():
    problema = crear_problema(MAT, [("T6", TUB, "6063-T5", 6000, 600)], [],
                              [("A", TUB, 1000, 1, "6063-T5", 100), ("B", TUB, 1000, 1, "6063-T5", 100)])
    assert [p.cliente for p in problema.piezas] == ["A", "B"]


def test_calidad_solo_hacia_arriba():
    problema = crear_problema(
        MAT, [("T6-63", TUB, "6063-T5", 6000, 600), ("T6-61", TUB, "6061-T6", 6000, 840)], [],
        [("A", TUB, 1000, 1, "6063-T5", 100), ("B", TUB, 1000, 1, "6061-T6", 150)],
    )
    pieza_63, pieza_61 = problema.piezas
    barra_63, barra_61 = problema.compras
    assert compatible(barra_63, pieza_63) and compatible(barra_61, pieza_63)   # igual o mejor
    assert compatible(barra_61, pieza_61) and not compatible(barra_63, pieza_61)  # nunca peor
    assert [f.id for f in problema.candidatas[1]] == ["T6-61"]


def test_inventario_cuesta_cero_y_cantidad_cero_se_ignora():
    problema = crear_problema(MAT, [("T6", TUB, "6063-T5", 6000, 600)],
                              [("R1", TUB, "6061-T6", 1500, 2), ("R2", TUB, "6063-T5", 900, 0)],
                              [("A", TUB, 1000, 1, "6063-T5", 100)])
    assert [(f.id, f.precio_centavos, f.existencias) for f in problema.inventario] == [("R1", 0, 2)]


def test_rechaza_pieza_que_no_cabe():
    # 5998 no es la barra completa y con los 3 mm del corte pasa de 6000.
    with pytest.raises(ErrorDeValidacion):
        crear_problema_simple([(5998, 1)], CATALOGO)


@pytest.mark.parametrize("renglones, catalogo", [
    ([], CATALOGO),
    ([(0, 1)], CATALOGO),
    ([(100.5, 1)], CATALOGO),
    ([(100, 0)], CATALOGO),
    ([(100, 1)], []),
    ([(100, 1)], [("A", 4000, 400), ("A", 6000, 600)]),
    ([(100, 1)], [("A", 4000, 400), ("B", 4000, 500)]),
    ([(100, 1)], [("A", 4000, -1)]),
])
def test_entradas_invalidas(renglones, catalogo):
    with pytest.raises(ErrorDeValidacion):
        crear_problema_simple(renglones, catalogo)


@pytest.mark.parametrize("materiales, inventario, pedido", [
    ([], [], [("A", TUB, 1000, 1, "6063-T5", 100)]),
    ([("6063-T5", 0)], [], [("A", TUB, 1000, 1, "6063-T5", 100)]),
    (MAT, [("R1", TUB, "7075-T6", 1000, 1)], [("A", TUB, 1000, 1, "6063-T5", 100)]),
    (MAT, [("B6", TUB, "6063-T5", 1000, 1)], [("A", TUB, 1000, 1, "6063-T5", 100)]),  # id repetido
    (MAT, [], [("A", TUB, 1000, 1, "6061-T6", 100)]),       # no se vende 6061 en ese perfil
    (MAT, [], [("A", "Canal U", 1000, 1, "6063-T5", 100)]),  # perfil inexistente
    (MAT, [], [("A", TUB, 1000, 1, "6063-T5", -5)]),         # precio de venta negativo
])
def test_entradas_invalidas_del_escenario_completo(materiales, inventario, pedido):
    with pytest.raises(ErrorDeValidacion):
        crear_problema(materiales, [("B6", TUB, "6063-T5", 6000, 600)], inventario, pedido)


def test_regla_de_corte():
    assert cabe(6000, 6000, 3)       # usa la barra completa
    assert cabe(2997, 2997, 3)       # coincide con el tramo restante
    assert not cabe(5998, 6000, 3)   # no deja espacio para el corte
    assert cabe(5997, 6000, 3)


def test_casos_de_borde_de_una_barra():
    # (orden, ultima_sin_corte, cortes, ajustes, sobrante)
    assert secuenciar(6000, [6000], 3)[1:] == (True, 0, 0, 0)
    assert secuenciar(6000, [3000, 2997], 3)[1:] == (True, 1, 1, 0)
    assert secuenciar(6000, [3000, 3000], 3) is None
    assert secuenciar(6000, [5998], 3) is None


def test_sin_perdida_de_disco_dos_mitades_si_salen():
    # Con 3 mm de disco dos piezas de 3000 no caben en 6000; con 0 mm sí.
    assert secuenciar(6000, [3000, 3000], 0)[1:] == (True, 1, 1, 0)


def test_la_secuencia_agrupa_medidas_iguales():
    orden, sin_corte, cortes, ajustes, sobrante = secuenciar(6000, [900, 1800, 900, 1800], 3)
    assert [[900, 1800, 900, 1800][i] for i in orden] == [1800, 1800, 900, 900]
    assert (sin_corte, cortes, ajustes, sobrante) == (False, 4, 2, 588)


def test_pieza_final_sin_corte_ahorra_un_ajuste():
    orden, sin_corte, cortes, ajustes, sobrante = secuenciar(6000, [1800, 1800, 900, 900, 588], 3)
    assert sin_corte and cortes == 4 and ajustes == 2 and sobrante == 0
    assert [1800, 1800, 900, 900, 588][orden[-1]] == 588
