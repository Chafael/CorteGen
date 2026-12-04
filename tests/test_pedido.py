"""Reglas del pedido: calidades, sobrantes del cliente y piezas agregadas después de aceptar."""
from cortegen.modelo import crear_problema
from cortegen.pedido import describir_calidad, retazos_usados, sobrantes_del_plan, ubicar_piezas_extra
from cortegen.referencias import first_fit_decreasing

MAT = [("6063-T5", 1), ("6061-T6", 2)]
CAT = [("T6-63", "Tubular 1 in", "6063-T5", 6000, 600), ("T6-61", "Tubular 1 in", "6061-T6", 6000, 840)]
INV = [("R1", "Tubular 1 in", "6061-T6", 2500, 1)]


def _problema(pedido):
    return crear_problema(MAT, CAT, INV, pedido, 3, 30, 10, 20, 300)


def test_calidades_con_nombre_sencillo_y_resistencia():
    estandar = describir_calidad("6063-T5", 1, 4)
    estructural = describir_calidad("6061-T6", 3, 4)
    assert (estandar["nombre"], estructural["nombre"]) == ("Estándar", "Estructural")
    assert estandar["resistencia"] < estructural["resistencia"] < describir_calidad("6082-T6", 4, 4)["resistencia"] == 1.0
    assert describir_calidad("7075-T6", 3, 3)["nombre"] == "Nivel 3"


def test_el_almacen_de_la_app_ordena_las_calidades_por_resistencia():
    from cortegen.pedido import CALIDADES
    from cortegen.pedidos import cargar_almacen
    almacen = cargar_almacen()
    niveles = {m["aleacion"]: m["nivel"] for m in almacen["materiales"]}
    assert set(niveles) == set(CALIDADES)
    # Más nivel nunca significa menos resistencia, y cada calidad tiene al menos una barra de su nivel o mejor.
    for a in niveles:
        for b in niveles:
            if niveles[a] > niveles[b]:
                assert CALIDADES[a]["fluencia_mpa"] >= CALIDADES[b]["fluencia_mpa"]
    for perfil in {c["perfil"] for c in almacen["catalogo"]}:
        mejor = max(niveles[c["aleacion"]] for c in almacen["catalogo"] if c["perfil"] == perfil)
        assert mejor == max(niveles.values())


def test_sobrantes_y_retazos_del_plan():
    problema = _problema([("Cliente", "Tubular 1 in", 2000, 2, "6063-T5", 100)])
    plan = first_fit_decreasing(problema)
    assert sum(s["largo_mm"] for s in sobrantes_del_plan(plan)) == sum(b.sobrante_mm for b in plan.barras)
    assert sum(retazos_usados(plan).values()) == plan.retazos_usados


def test_pieza_extra_que_cabe_en_un_sobrante_solo_cobra_la_pieza():
    problema = _problema([("Cliente", "Tubular 1 in", 1000, 1, "6063-T5", 100)])
    sobrantes = [{"barra": 1, "perfil": "Tubular 1 in", "aleacion": "6063-T5", "nivel": 1, "largo_mm": 4997}]
    r = ubicar_piezas_extra(problema, sobrantes, "Tubular 1 in", "6063-T5", 1500, 2, 15000)
    assert r["ok"] and r["cargo_centavos"] == 30000
    assert r["sobrantes"][0]["largo_mm"] == 4997 - 2 * (1500 + 3)
    assert sobrantes[0]["largo_mm"] == 4997  # no modifica la lista original


def test_pieza_extra_que_no_cabe_cobra_la_barra_completa():
    problema = _problema([("Cliente", "Tubular 1 in", 1000, 1, "6063-T5", 100)])
    sobrantes = [{"barra": 1, "perfil": "Tubular 1 in", "aleacion": "6063-T5", "nivel": 1, "largo_mm": 400}]
    r = ubicar_piezas_extra(problema, sobrantes, "Tubular 1 in", "6063-T5", 1500, 1, 15000)
    assert r["ok"] and r["cargo_centavos"] == 60000          # la barra más barata compatible
    assert "se cobra completa" in r["movimientos"][0]["de"]
    # Una segunda pieza igual ya sale del sobrante de esa barra nueva.
    r2 = ubicar_piezas_extra(problema, sobrantes, "Tubular 1 in", "6063-T5", 1500, 2, 15000)
    assert r2["cargo_centavos"] == 60000 + 15000


def test_pieza_extra_nunca_baja_de_calidad():
    problema = _problema([("Cliente", "Tubular 1 in", 1000, 1, "6063-T5", 100)])
    sobrantes = [{"barra": 1, "perfil": "Tubular 1 in", "aleacion": "6063-T5", "nivel": 1, "largo_mm": 5000}]
    r = ubicar_piezas_extra(problema, sobrantes, "Tubular 1 in", "6061-T6", 1000, 1, 15000)
    assert r["cargo_centavos"] == 84000  # el sobrante estándar no sirve: compra una reforzada


def test_pieza_extra_imposible():
    problema = _problema([("Cliente", "Tubular 1 in", 1000, 1, "6063-T5", 100)])
    assert not ubicar_piezas_extra(problema, [], "Tubular 1 in", "6063-T5", 7000, 1, 100)["ok"]
    assert not ubicar_piezas_extra(problema, [], "Ángulo 1 in", "6063-T5", 1000, 1, 100)["ok"]
