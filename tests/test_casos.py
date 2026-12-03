"""Todos los casos límite deben dar el resultado esperado."""
import pytest

from cortegen.casos import CASOS, ejecutar_caso


@pytest.mark.parametrize("caso", CASOS, ids=[c["nombre"] for c in CASOS])
def test_caso_limite(caso):
    resultado = ejecutar_caso(caso)
    assert resultado["correcto"], resultado["obtenido"]
