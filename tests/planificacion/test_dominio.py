from dataclasses import replace
from decimal import Decimal

import pytest

from cortegen.planificacion.dominio import (
    BarraInventario,
    Configuracion,
    Escenario,
    Maquina,
    OfertaCompra,
    Parametros,
    Perfil,
    Pieza,
)
from cortegen.planificacion.reglas import configuraciones_factibles, validar_escenario
from cortegen.planificacion.unidades import longitud_cmm, milisegundos


def escenario_minimo():
    return Escenario(
        perfiles=(Perfil("P", Decimal(20), Decimal("3.175")),),
        piezas=(Pieza("p", "pedido", "cliente", "P", 199500),),
        inventario=(BarraInventario("I", "P", 199700),),
        ofertas=(OfertaCompra("V", "P", 300000, 14000),),
        maquinas=(Maquina("M", "H"),),
        configuraciones=(Configuracion("C", "M", "H", frozenset({"P"}), 200, Decimal(180)),),
    )


def test_conversiones_no_recortan_precision_y_redondean_eventos():
    assert longitud_cmm("1.70") == 170
    assert longitud_cmm("1995") == 199500
    assert milisegundos(Decimal("0.0005")) == 1
    for valor in (True, "NaN", "Infinity", "1.701", "-1"):
        with pytest.raises(ValueError):
            longitud_cmm(valor)


def test_perdida_de_configuracion_decide_factibilidad():
    e = escenario_minimo()
    ancho = replace(e.configuraciones[0], id="ANCHO", kerf_cmm=300)
    e = replace(e, configuraciones=(ancho, *e.configuraciones))
    validar_escenario(e)
    assert [c.id for c in configuraciones_factibles(e, e.piezas[0], "P", 199700)] == ["C"]
    assert not configuraciones_factibles(e, e.piezas[0], "OTRO", 199700)


@pytest.mark.parametrize(
    "cambio",
    [
        {"habilitada": False},
        {"entrada_minima_cmm": 400000},
        {"pieza_minima_cmm": 200000},
        {"accesorios_requeridos": frozenset({"apoyo"})},
        {"perfiles_compatibles": frozenset()},
    ],
)
def test_se_rechaza_cobertura_comercial_sin_configuracion_disponible(cambio):
    e = escenario_minimo()
    e = replace(e, configuraciones=(replace(e.configuraciones[0], **cambio),))
    with pytest.raises(ValueError, match="cobertura comercial"):
        validar_escenario(e)


def test_inventario_no_sustituye_cobertura_comercial_y_exacta_no_exige_sierra():
    e = escenario_minimo()
    e = replace(e, ofertas=(replace(e.ofertas[0], longitud_cmm=100),))
    with pytest.raises(ValueError, match="cobertura comercial"):
        validar_escenario(e)
    e = replace(
        e, ofertas=(replace(e.ofertas[0], longitud_cmm=199500),), maquinas=(), configuraciones=()
    )
    validar_escenario(e)


@pytest.mark.parametrize(
    "cambio",
    [
        {"piezas": ()},
        {"piezas": [Pieza("p", "o", "c", "P", 100)]},
        {"accesorios": set()},
        {"perfiles": (Perfil("Q", 20, 2),)},
        {"maquinas": ()},
    ],
)
def test_escenarios_invalidos(cambio):
    with pytest.raises(ValueError):
        validar_escenario(replace(escenario_minimo(), **cambio))


def test_ids_y_unidades_se_validan_al_crear_entidades():
    for construir in [
        lambda: OfertaCompra("V", "P", 1000, 0),
        lambda: BarraInventario("I", "P", True),
        lambda: Perfil("P", "NaN", 1),
        lambda: Parametros(carga_ms=0),
        lambda: Pieza(" p", "o", "c", "P", 100),
    ]:
        with pytest.raises(ValueError):
            construir()
