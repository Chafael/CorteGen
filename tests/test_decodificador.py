"""El decodificador reproduce ejemplos hechos a mano y siempre da planes válidos."""
import random

from cortegen.decodificador import decodificar, describir_paso
from cortegen.modelo import crear_problema, crear_problema_simple
from cortegen.pedidos import generar_pedido
from cortegen.plan import verificar_plan

CATALOGO = [("B4000", 4000, 400), ("B6000", 6000, 650)]
TUB, ANG = "Tubular 1 in", "Ángulo 1 in"
MAT = [("6063-T5", 1), ("6061-T6", 2)]


def problema_de_4():
    return crear_problema_simple([(1800, 2), (900, 2)], CATALOGO)


def test_ejemplo_dos_barras_de_4000():
    #        p (orden)             a (barra)       m (material)  s (presentación)
    claves = [0.1, 0.3, 0.2, 0.4] + [0, 0, 0, 0.5] + [0] * 4 + [0] * 4
    plan = decodificar(problema_de_4(), claves)
    assert [b.fuente.id for b in plan.barras] == ["B4000", "B4000"]
    assert [[p.longitud_mm for p in b.piezas] for b in plan.barras] == [[1800, 900], [1800, 900]]
    assert plan.objetivos == (80000, 2, 180000)
    assert plan.longitudes_sobrantes == [1294, 1294]


def test_ejemplo_una_barra_de_6000():
    claves = [0.1, 0.3, 0.2, 0.4] + [0] * 4 + [0] * 4 + [0.9] * 4
    plan = decodificar(problema_de_4(), claves)
    assert [b.fuente.id for b in plan.barras] == ["B6000"]
    # Aunque las piezas se incorporan alternadas, la secuencia física agrupa las medidas.
    assert [p.longitud_mm for p in plan.barras[0].piezas] == [1800, 1800, 900, 900]
    assert plan.objetivos == (65000, 1, 110000)


def test_la_clave_de_material_elige_la_aleacion():
    problema = crear_problema(
        MAT, [("T6-63", TUB, "6063-T5", 6000, 600), ("T6-61", TUB, "6061-T6", 6000, 840)], [],
        [("A", TUB, 1000, 1, "6063-T5", 100)],
    )
    assert decodificar(problema, [0, 0, 0.2, 0]).barras[0].fuente.aleacion == "6063-T5"
    assert decodificar(problema, [0, 0, 0.7, 0]).barras[0].fuente.aleacion == "6061-T6"


def test_no_usa_un_retazo_mas_veces_de_las_que_existe():
    problema = crear_problema(MAT, [("T6", TUB, "6063-T5", 6000, 600)], [("R1", TUB, "6063-T5", 1000, 1)],
                              [("A", TUB, 950, 3, "6063-T5", 100)])
    # Todas las piezas intentan abrir barra y elegir el retazo (s = 0 lo pone primero).
    plan = decodificar(problema, [0.1, 0.2, 0.3] + [0.99] * 3 + [0] * 3 + [0] * 3)
    assert sum(1 for b in plan.barras if b.fuente.id == "R1") == 1
    assert verificar_plan(problema, plan)["existencias_ok"]


def test_la_traza_no_cambia_el_plan_y_explica_cada_pieza():
    problema = crear_problema_simple([(1800, 2), (900, 2)], [("B4000", 4000, 400), ("B6000", 6000, 600)])
    claves = [0.1, 0.3, 0.2, 0.4] + [0, 0, 0, 0.5] + [0] * 8
    traza = []
    assert decodificar(problema, claves, traza) == decodificar(problema, claves)
    assert [paso["pieza"].id_pieza for paso in traza] == ["P1", "P3", "P2", "P4"]
    assert [paso["abre"] for paso in traza] == [True, False, True, False]
    assert traza[-1]["restante"] == 1294
    assert all(describir_paso(paso, 3) for paso in traza)


def test_cualquier_cromosoma_da_un_plan_valido():
    rng = random.Random(42)
    materiales = MAT
    catalogo = [("T4-63", TUB, "6063-T5", 4000, 400), ("T6-63", TUB, "6063-T5", 6000, 600),
                ("T6-61", TUB, "6061-T6", 6000, 840), ("A6-63", ANG, "6063-T5", 6000, 480),
                ("A6-61", ANG, "6061-T6", 6000, 660)]
    inventario = [("R1", TUB, "6061-T6", 2500, 1), ("R2", TUB, "6063-T5", 1500, 2), ("R3", ANG, "6061-T6", 1800, 1)]
    for caso in range(200):
        renglones = generar_pedido(materiales, catalogo, rng.randint(1, 6), 200, 5900, 1, 5,
                                   rng.randint(1, 3), 120, caso, 3)
        problema = crear_problema(materiales, catalogo, inventario, renglones)
        plan = decodificar(problema, [rng.random() for _ in range(4 * problema.n)])
        chequeo = verificar_plan(problema, plan)
        assert all(v for k, v in chequeo.items() if k.endswith("_ok")), chequeo
        assert plan.sobrantes == len(plan.longitudes_sobrantes)
