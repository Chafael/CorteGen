from decimal import Decimal

import pytest

from cortegen.planificacion.dominio import (
    BarraInventario,
    Configuracion,
    Escenario,
    Maquina,
    OfertaCompra,
    Perfil,
    Pieza,
)


@pytest.fixture
def ejemplo_pdf():
    return Escenario(
        perfiles=(Perfil("P", Decimal(20), Decimal("3.175")),),
        piezas=tuple(
            Pieza(f"P{i}", pedido, f"CLI-{pedido}", "P", longitud * 100)
            for i, pedido, longitud in [
                (1, "A", 1200),
                (2, "B", 795),
                (3, "A", 1000),
                (4, "B", 1995),
            ]
        ),
        inventario=(BarraInventario("01-I1", "P", 200000),),
        ofertas=(
            OfertaCompra("02-C1", "P", 200000, 10000),
            OfertaCompra("03-C2", "P", 300000, 14000),
        ),
        maquinas=(Maquina("M1", "H01"), Maquina("M2", "H03")),
        configuraciones=(
            Configuracion("A", "M1", "H01", frozenset({"P"}), 200, Decimal(180)),
            Configuracion("B", "M2", "H03", frozenset({"P"}), 300, Decimal(300)),
        ),
    )


@pytest.fixture
def claves_pdf():
    return ((0.1, 0.2, 0.1, 0.1), (0.2, 0.1, 0.8, 0.1), (0.3, 0.9, 0.9, 0.9), (0.4, 0.1, 0.2, 0.1))


@pytest.fixture
def ejemplo_v3():
    return Escenario(
        perfiles=(Perfil("P06", Decimal("50.8"), Decimal("3.175")),),
        piezas=tuple(
            Pieza(f"P{i}", pedido, f"CLI-{pedido}", "P06", longitud * 100)
            for i, pedido, longitud in [
                (1, "A", 1200),
                (2, "A", 1800),
                (3, "B", 1000),
                (4, "B", 1500),
            ]
        ),
        inventario=(BarraInventario("I1", "P06", 400000), BarraInventario("I2", "P06", 300000)),
        ofertas=(
            OfertaCompra("V1", "P06", 350000, 35000),
            OfertaCompra("V2", "P06", 600000, 54000),
        ),
        maquinas=(Maquina("M01", "H01"), Maquina("M02", "H02")),
        configuraciones=(
            Configuracion("C01", "M01", "H01", frozenset({"P06"}), 170, Decimal(180), 14500),
            Configuracion("C02", "M02", "H02", frozenset({"P06"}), 200, Decimal(240), 14000),
        ),
    )
