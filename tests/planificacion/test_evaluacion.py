from dataclasses import replace
from decimal import Decimal

import pytest

from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.dominio import Evaluacion, OfertaCompra, Referencias
from cortegen.planificacion.evaluacion import calcular_referencias, evaluar, puntuar


@pytest.mark.parametrize("remanente,f", [(0, 0), (1, 2), (29999, 2), (30000, 1), (30001, 1)])
def test_f_solo_cuenta_remanentes_finales_con_limite_exacto(ejemplo_pdf, remanente, f):
    pieza = replace(ejemplo_pdf.piezas[0], longitud_cmm=100000)
    e = replace(
        ejemplo_pdf,
        piezas=(pieza,),
        inventario=(),
        ofertas=(OfertaCompra("V", "P", 100200 + remanente, 10000),),
        configuraciones=ejemplo_pdf.configuraciones[:1],
        maquinas=ejemplo_pdf.maquinas[:1],
    )
    assert evaluar(e, decodificar(e, ((0, 0, 0, 0),))).fragmentacion == f


def test_referencias_no_dependen_de_la_poblacion_y_j_cero_compra(ejemplo_pdf):
    refs = calcular_referencias(ejemplo_pdf)
    assert puntuar(Evaluacion(0, 0, 0), refs) == Decimal(0)
    assert calcular_referencias(ejemplo_pdf) == refs
    with pytest.raises(ValueError):
        Referencias(0, 1, 1)
    with pytest.raises(ValueError):
        Evaluacion(-1, 0, 0)


@pytest.mark.parametrize("pesos", [(1, 1, 1), (-1, 1, 1), ("NaN", 0, 1), (1, 0)])
def test_pesos_de_recomendacion_invalidos(pesos):
    with pytest.raises(ValueError):
        puntuar(Evaluacion(1, 1, 1), Referencias(1, 1, 1), pesos)
