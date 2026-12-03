"""Los 10 casos de rendimiento deben cumplirse."""
import pytest

from cortegen.rendimiento import CASOS, ejecutar_caso


def test_estructura_de_los_casos():
    principales = [c for c in CASOS if c["tipo"] == "Principal"]
    respaldo = [c for c in CASOS if c["tipo"] == "Respaldo"]
    assert len(principales) == 3 and len(respaldo) == 7
    ids = {c["id"] for c in principales}
    assert all(c["respalda"] in ids for c in respaldo)
    assert all(any(r["respalda"] == p["id"] for r in respaldo) for p in principales)


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_caso_de_rendimiento(caso):
    resultado = ejecutar_caso(caso)
    assert resultado["correcto"], resultado["obtenido"]
