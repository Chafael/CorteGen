"""Las existencias editadas son unidades físicas finitas, nunca ofertas nuevas."""

from pathlib import Path

import pytest

from cortegen.interfaz.inventario import barras_desde_filas, filas_inventario
from cortegen.planificacion.entrada_json import cargar_escenario


@pytest.fixture
def base():
    return cargar_escenario(
        Path(__file__).resolve().parents[1] / "datos/planificacion/catalogo_base.json"
    )


def test_edicion_sin_cambios_conserva_identidades_y_vacio_es_inventario_valido(base):
    assert barras_desde_filas(base, filas_inventario(base)) == base.inventario
    assert barras_desde_filas(base, []) == ()


def test_cantidad_expande_unidades_sin_cambiar_ofertas(base):
    fila = filas_inventario(base)[0]
    fila["cantidad"] = 2
    barras = barras_desde_filas(base, [fila])
    assert [b.id for b in barras] == [f"{fila['id']}-U0001", f"{fila['id']}-U0002"]
    assert all(b.longitud_cmm == base.inventario[0].longitud_cmm for b in barras)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("id", None),
        ("perfil", "NO-EXISTE"),
        ("cantidad", 1.5),
        ("longitud_mm", 0),
        ("longitud_mm", 1.001),
    ],
)
def test_rechaza_existencias_no_representables(base, campo, valor):
    fila = filas_inventario(base)[0]
    fila[campo] = valor
    with pytest.raises(ValueError, match="Inventario, fila 1"):
        barras_desde_filas(base, [fila])


def test_rechaza_colisiones_entre_unidades_y_catalogo(base):
    fila = filas_inventario(base)[0]
    with pytest.raises(ValueError, match="ID repetido"):
        barras_desde_filas(base, [fila, fila])
    fila["id"] = base.ofertas[0].id
    with pytest.raises(ValueError, match="ID repetido"):
        barras_desde_filas(base, [fila])
