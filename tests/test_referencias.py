"""Frentes exactos conocidos, FFD y medida de cobertura."""
import itertools

import pytest

from cortegen.dominancia import ArchivoNoDominado
from cortegen.modelo import crear_problema, crear_problema_simple, compatible
from cortegen.pedidos import cargar_datos, problema_de_escenario
from cortegen.plan import secuenciar, tiempo_barra_ms, verificar_plan
from cortegen.referencias import cobertura, first_fit_decreasing, frente_exacto

NUEVE = [(3500, 1), (3300, 1), (3200, 1), (2800, 1), (1700, 3), (1600, 1), (1200, 1)]
OCHO = [(2400, 2), (2000, 2), (1000, 2), (500, 2)]
TUB, ANG = "Tubular 1 in", "Ángulo 1 in"
MAT = [("6063-T5", 1), ("6061-T6", 2)]


def problema(renglones, precio_6m=600):
    return crear_problema_simple(renglones, [("B4000", 4000, 400), ("B6000", 6000, precio_6m)])


@pytest.mark.parametrize("renglones, precio_6m, esperado", [
    ([(1800, 2), (900, 2)], 650, [(65000, 1, 110000)]),
    ([(1800, 6)], 650, [(120000, 3, 210000), (130000, 2, 160000)]),
    (OCHO, 650, [(130000, 2, 300000), (145000, 3, 290000), (170000, 3, 250000)]),
    (OCHO, 600, [(120000, 2, 300000), (140000, 3, 290000), (160000, 3, 250000)]),
    # Con el mismo precio por metro, F separa dos planes de igual costo.
    (NUEVE, 600, [(240000, 4, 390000), (240000, 5, 380000)]),
])
def test_frentes_exactos_conocidos(renglones, precio_6m, esperado):
    assert frente_exacto(problema(renglones, precio_6m)) == esperado


def test_escenario_del_retazo_de_mejor_aleacion():
    datos = cargar_datos()
    escenario = next(e for e in datos["escenarios"] if e["nombre"].startswith("El retazo"))
    p = problema_de_escenario(escenario, datos["parametros"])
    # Con el retazo R1 de 6061: $400. Sin él, una sola barra de 6061 para las tres piezas: $840.
    assert frente_exacto(p) == [(40000, 2, 130000), (84000, 1, 100000)]


def _particiones(elementos):
    if not elementos:
        yield []
        return
    primero, resto = elementos[0], elementos[1:]
    for particion in _particiones(resto):
        for i in range(len(particion)):
            yield particion[:i] + [[primero] + particion[i]] + particion[i + 1:]
        yield [[primero]] + particion


def _frente_por_enumeracion(p):
    """Segundo procedimiento independiente: todas las particiones y todas las fuentes por grupo."""
    archivo = ArchivoNoDominado()
    for particion in _particiones(list(range(p.n))):
        opciones_por_barra = []
        for grupo in particion:
            piezas = [p.piezas[i] for i in grupo]
            opciones = []
            for fuente in p.fuentes:
                if not all(compatible(fuente, x) for x in piezas):
                    continue
                r = secuenciar(fuente.longitud_mm, [x.longitud_mm for x in piezas], p.perdida_corte_mm)
                if r:
                    opciones.append((fuente, (fuente.precio_centavos, 1 if r[4] > 0 else 0,
                                              tiempo_barra_ms(p, r[2], r[3]))))
            opciones_por_barra.append(opciones)
        for combinacion in itertools.product(*opciones_por_barra):
            usos = {}
            for fuente, _ in combinacion:
                if fuente.es_inventario:
                    usos[fuente.id] = usos.get(fuente.id, 0) + 1
            if any(usos.get(f.id, 0) > f.existencias for f in p.inventario):
                continue
            archivo.agregar(tuple(sum(v) for v in zip(*(o for _, o in combinacion))))
    return archivo.frente()


def test_frente_exacto_coincide_con_enumeracion_directa():
    assert _frente_por_enumeracion(problema([(2400, 1), (2000, 2), (1000, 2), (500, 2)])) == \
        frente_exacto(problema([(2400, 1), (2000, 2), (1000, 2), (500, 2)]))


def test_frente_exacto_con_inventario_coincide_con_enumeracion_directa():
    p = crear_problema(
        MAT,
        [("T4-63", TUB, "6063-T5", 4000, 400), ("T6-61", TUB, "6061-T6", 6000, 840), ("A6-63", ANG, "6063-T5", 6000, 480)],
        [("R1", TUB, "6061-T6", 2500, 1), ("R2", TUB, "6063-T5", 1500, 2)],
        [("A", TUB, 1450, 2, "6063-T5", 180), ("B", TUB, 2100, 1, "6061-T6", 320), ("B", ANG, 760, 2, "6063-T5", 70)],
    )
    assert _frente_por_enumeracion(p) == frente_exacto(p)


def test_ffd_produce_un_plan_valido_con_inventario():
    datos = cargar_datos()
    p = problema_de_escenario(datos["escenarios"][0], datos["parametros"])
    chequeo = verificar_plan(p, first_fit_decreasing(p))
    assert all(v for k, v in chequeo.items() if k.endswith("_ok"))


def test_cobertura():
    assert cobertura([(1, 1, 1)], [(2, 2, 2), (1, 1, 1)]) == 0.5  # el empate no cuenta
    assert cobertura([(1, 1, 1)], []) is None
