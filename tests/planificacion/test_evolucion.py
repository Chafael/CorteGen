import random
from dataclasses import replace

import pytest

from cortegen.planificacion.dominio import Atencion, Evaluacion, OfertaCompra, Plan
from cortegen.planificacion.evaluacion import aptitud
from cortegen.planificacion.evolucion import (
    ArchivoPlanes,
    Clasificacion,
    ConfigAG,
    Individuo,
    clasificar,
    ejecutar_ag,
    firma_fisica,
    supervivencia,
    torneo,
)
from cortegen.planificacion.recomendacion import seleccionar_alternativas
from cortegen.planificacion.verificacion import verificar_plan


def sintetico(id, vector):
    # Vectores abstractos para probar selección, no resultados de manufactura.
    plan = Plan((), (Atencion(str(id), 1, None, 0, 0),), ())
    return Individuo(id, (), plan, Evaluacion(*vector), 0)


def test_recorte_sin_proteccion_de_puntuacion_escalar():
    puntos = tuple(
        sintetico(i, v) for i, v in enumerate(((0, 1000, 1), (400, 400, 1), (1000, 100, 1)))
    )
    # El interior gana con la aptitud multiplicativa vieja; aquí sobreviven extremos.
    assert {i.id for i in supervivencia(puntos, 2, random.Random(42))} == {0, 2}
    a = clasificar(puntos)
    assert [x.rango for x in a] == [1, 1, 1] and a[1].distancia == 2


def test_torneo_prefiere_rango_antes_que_distancia():
    puntos = (sintetico(0, (0, 1, 1)), sintetico(1, (1, 2, 2)))
    atributos = (Clasificacion(1, 0.1), Clasificacion(2, float("inf")))
    assert all(torneo(puntos, atributos, random.Random(seed)).id == 0 for seed in range(10))


def test_archivo_guarda_planes_equivalentes_y_retira_dominados():
    archivo = ArchivoPlanes()
    a, b, c = sintetico(0, (4, 4, 4)), sintetico(1, (4, 4, 4)), sintetico(2, (3, 3, 3))
    archivo.agregar(a)
    archivo.agregar(b)
    archivo.agregar(replace(a, id=9))
    assert [i.id for i in archivo.planes()] == [0, 1]
    archivo.agregar(c)
    assert archivo.planes() == (c,)


@pytest.mark.parametrize("p", [2, 7, 10])
def test_presupuesto_reproduccion_y_planes_completos(ejemplo_pdf, p):
    config = ConfigAG(poblacion=p, generaciones=4, semilla=7)
    a, b = ejecutar_ag(ejemplo_pdf, config), ejecutar_ag(ejemplo_pdf, config)
    assert a.evaluaciones == p * 5 and len(a.poblacion) == p and len(a.historial) == 5
    assert a.poblacion == b.poblacion and a.archivo == b.archivo and a.historial == b.historial
    assert a.p_mutacion_usada == 1 / 16
    assert all(x["A_archivo"] <= y["A_archivo"] for x, y in zip(a.historial, a.historial[1:]))
    for i in a.poblacion + a.archivo:
        verificar_plan(ejemplo_pdf, i.plan)
        assert all(0 <= v < 1 for v in i.claves)
    assert len({firma_fisica(i.plan) for i in a.archivo}) == len(a.archivo)


def test_aptitud_no_modifica_la_busqueda(ejemplo_pdf):
    config = ConfigAG(poblacion=12, generaciones=5, semilla=2)
    a = ejecutar_ag(ejemplo_pdf, config)
    b = ejecutar_ag(ejemplo_pdf, config)
    assert a.poblacion == b.poblacion and a.archivo == b.archivo
    assert seleccionar_alternativas(a)[0].aptitud == max(x.aptitud for x in seleccionar_alternativas(a))


def test_evolucion_de_aptitud_mide_candidatos_antes_de_poda(ejemplo_pdf, monkeypatch):
    from cortegen.planificacion import evolucion

    supervivencia_original = evolucion.supervivencia
    candidatos_vistos = []

    def registrar_candidatos(candidatos, cantidad, rng):
        candidatos_vistos.append(tuple(candidatos))
        return supervivencia_original(candidatos, cantidad, rng)

    monkeypatch.setattr(evolucion, "supervivencia", registrar_candidatos)
    r = ejecutar_ag(ejemplo_pdf, ConfigAG(poblacion=8, generaciones=2, semilla=7))
    assert len(candidatos_vistos) == 2
    conjuntos = (candidatos_vistos[0][:8], *candidatos_vistos)
    for fila, candidatos in zip(r.historial, conjuntos):
        valores = [aptitud(i.evaluacion, r.referencias) for i in candidatos]
        assert fila["A_mejor_pre_poda"] == float(max(valores))
        assert fila["A_promedio_pre_poda"] == float(sum(valores) / len(valores))
        assert fila["A_peor_pre_poda"] == float(min(valores))
        assert fila["A_mejor_pre_poda"] >= fila["A_promedio_pre_poda"] >= fila["A_peor_pre_poda"]


def test_una_sola_solucion_no_rellena_con_repetidos(ejemplo_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=(replace(ejemplo_pdf.piezas[0], longitud_cmm=200000),),
        inventario=(),
        ofertas=(OfertaCompra("V", "P", 200000, 10000),),
        maquinas=(),
        configuraciones=(),
    )
    resultado = ejecutar_ag(e, ConfigAG(poblacion=8, generaciones=3))
    assert len(resultado.archivo) == len(seleccionar_alternativas(resultado)) == 1
    assert resultado.evaluaciones == 32


@pytest.mark.parametrize(
    "config",
    [
        dict(poblacion=True),
        dict(poblacion=1),
        dict(generaciones=-1),
        dict(p_cruce=float("nan")),
        dict(p_mutacion=1.1),
    ],
)
def test_configuracion_invalida(config):
    with pytest.raises(ValueError):
        ConfigAG(**config)
