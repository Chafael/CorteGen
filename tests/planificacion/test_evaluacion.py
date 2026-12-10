from dataclasses import replace

import pytest

from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.comparacion import heuristica_determinista
from cortegen.planificacion.dominio import Evaluacion, OfertaCompra, Referencias
from cortegen.planificacion.evaluacion import calcular_referencias, evaluar, aptitud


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


def test_referencias_ffd_no_dependen_de_la_poblacion_y_aptitud_cero(ejemplo_pdf):
    refs = calcular_referencias(ejemplo_pdf)
    ffd = heuristica_determinista(ejemplo_pdf).archivo[0].evaluacion
    assert (refs.costo_centavos, refs.tiempo_ms, refs.fragmentacion) == ffd.objetivos
    assert aptitud(Evaluacion(0, 0, 0), refs) == 1
    assert calcular_referencias(ejemplo_pdf) == refs
    with pytest.raises(ValueError):
        Referencias(0, 1, 1)
    with pytest.raises(ValueError):
        Evaluacion(-1, 0, 0)


def test_referencias_naturales_si_ffd_no_compra_ni_deja_fragmentos(ejemplo_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=(replace(ejemplo_pdf.piezas[0], longitud_cmm=200000),),
        maquinas=(),
        configuraciones=(),
    )
    refs = calcular_referencias(e)
    assert refs.costo_centavos == min(f.precio_centavos for f in e.ofertas)
    assert refs.fragmentacion == 1
    assert refs.tiempo_ms > 0
    assert aptitud(Evaluacion(0, 0, 0), refs) == 1


def test_aptitud_producto_y_dominancia():
    refs = Referencias(100, 50, 2)
    assert aptitud(Evaluacion(100, 50, 2), refs) == 1 / 8
    assert aptitud(Evaluacion(0, 0, 0), refs) == 1
    assert aptitud(Evaluacion(50, 25, 1), refs) > aptitud(Evaluacion(100, 50, 2), refs)
