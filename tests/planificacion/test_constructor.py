import random
from collections import Counter
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal

import pytest

from cortegen.planificacion.constructor import decodificar, elegir, filas_desde_vector
from cortegen.planificacion.dominio import (
    BarraInventario,
    Maquina,
    OfertaCompra,
    Pieza,
    TipoEvento,
)
from cortegen.planificacion.evaluacion import calcular_referencias, evaluar, puntuar
from cortegen.planificacion.verificacion import verificar_plan


def test_ejemplo_pdf_completo_con_dos_pedidos(ejemplo_pdf, claves_pdf):
    plan = decodificar(ejemplo_pdf, claves_pdf)
    assert [a.pieza_id for a in plan.atenciones] == ["P1", "P2", "P3", "P4"]
    assert [b.fuente_id for b in plan.barras] == ["01-I1", "03-C2"]
    assert [a.configuracion_id for a in plan.atenciones] == ["A", "A", "B", "A"]
    assert [a.restante_despues_cmm for a in plan.atenciones] == [79800, 100, 199700, 0]
    assert [
        sum(e.duracion_ms for e in plan.eventos if e.pieza_id == p.id) for p in ejemplo_pdf.piezas
    ] == [43667, 23667, 41000, 68667]
    resultado = evaluar(ejemplo_pdf, plan)
    assert resultado.objetivos == (14000, 177001, 2)
    refs = calcular_referencias(ejemplo_pdf)
    assert (refs.costo_centavos, refs.tiempo_ms, refs.fragmentacion) == (56000, 754668, 8)
    assert puntuar(resultado, refs) == Decimal("0.245362464024")
    piezas = {p.id: p for p in ejemplo_pdf.piezas}
    assert all(
        {piezas[a.pieza_id].pedido_id for a in plan.atenciones if a.barra_id == b.id} == {"A", "B"}
        for b in plan.barras
    )


@pytest.mark.parametrize(
    "h2,h3,tiempo,fragmentacion,j",
    [
        (0.1, 0.1, 134668, 4, "0.278534004357"),
        (0.9, 0.9, 219334, 0, "0.212190923691"),
    ],
)
def test_compensacion_entre_herramienta_tiempo_y_remanentes(
    ejemplo_pdf, claves_pdf, h2, h3, tiempo, fragmentacion, j
):
    claves = [list(fila) for fila in claves_pdf]
    claves[1][3], claves[2][3] = h2, h3
    resultado = evaluar(ejemplo_pdf, decodificar(ejemplo_pdf, claves))
    assert resultado.objetivos == (14000, tiempo, fragmentacion)
    assert puntuar(resultado, calcular_referencias(ejemplo_pdf)) == Decimal(j)


def test_ejemplo_v3_confirma_el_j_antes_pendiente(ejemplo_v3):
    claves = (
        (0.6, 0.65, 0.4, 0.8),
        (0.1, 0.7, 0.1, 0.2),
        (0.35, 0.2, 0.9, 0.8),
        (0.85, 0.2, 0.3, 0.2),
    )
    plan = decodificar(ejemplo_v3, claves)
    assert [a.pieza_id for a in plan.atenciones] == ["P2", "P3", "P1", "P4"]
    assert [b.restante_cmm for b in plan.barras] == [119630, 79630]
    assert Counter(e.tipo for e in plan.eventos) == {
        TipoEvento.CARGA: 2,
        TipoEvento.RECARGA: 2,
        TipoEvento.AJUSTE: 4,
        TipoEvento.SUJECION: 4,
        TipoEvento.CORTE: 4,
        TipoEvento.TRASLADO: 2,
    }
    evaluacion = evaluar(ejemplo_v3, plan)
    assert evaluacion.objetivos == (35000, 257266, 2)
    refs = calcular_referencias(ejemplo_v3)
    assert (refs.costo_centavos, refs.tiempo_ms, refs.fragmentacion) == (216000, 795732, 8)
    assert puntuar(evaluacion, refs) == Decimal("0.228010721924")


def test_compras_ilimitadas_y_estado_inicial_repetible(ejemplo_pdf):
    rng = random.Random(12)
    escenario = replace(ejemplo_pdf, inventario=())
    claves = tuple((rng.random(), 0.999, 0.999, rng.random()) for _ in escenario.piezas)
    plan = decodificar(escenario, claves)
    assert len(plan.barras) == 4 and {b.fuente_id for b in plan.barras} == {"03-C2"}
    assert evaluar(escenario, plan).costo_centavos == 4 * 14000
    assert decodificar(escenario, claves) == plan
    assert len(escenario.ofertas) == 2
    with pytest.raises(FrozenInstanceError):
        escenario.piezas[0].longitud_cmm = 5


def test_p_no_se_reemplaza_por_orden_de_longitud_y_desempata_por_id(ejemplo_pdf):
    claves = ((0, 0, 0, 0),) * 4
    e = replace(ejemplo_pdf, piezas=tuple(reversed(ejemplo_pdf.piezas)))
    assert [a.pieza_id for a in decodificar(e, claves).atenciones] == ["P1", "P2", "P3", "P4"]


@pytest.mark.parametrize("clave", [True, -0.1, 1, float("nan"), float("inf"), "0.1"])
def test_claves_invalidas_incluso_si_el_gen_esta_inactivo(ejemplo_pdf, claves_pdf, clave):
    filas = [list(f) for f in claves_pdf]
    filas[-1][2] = clave  # s de P4 normalmente no se utiliza
    with pytest.raises(ValueError, match="clave"):
        decodificar(ejemplo_pdf, filas)


def test_adaptador_explicito_y_listas_vacias(ejemplo_pdf, claves_pdf):
    vector = [v for fila in claves_pdf for v in fila]
    assert filas_desde_vector(vector, 4) == claves_pdf
    for filas in [(), ((0.1, 0.2, 0.3),) * 4, vector]:
        with pytest.raises(ValueError):
            decodificar(ejemplo_pdf, filas)
    with pytest.raises(ValueError):
        elegir(0.5, 0)
    with pytest.raises(ValueError):
        filas_desde_vector(vector[:-1], 4)


def test_entrega_exacta_sin_herramienta_y_sin_kerf(ejemplo_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=(replace(ejemplo_pdf.piezas[0], longitud_cmm=200000),),
        maquinas=(),
        configuraciones=(),
    )
    plan = decodificar(e, ((0, 0, 0, 0),))
    assert plan.atenciones[0].configuracion_id is None
    assert plan.barras[0].restante_cmm == 0
    assert [v.tipo for v in plan.eventos] == [TipoEvento.CARGA, TipoEvento.ENTREGA_EXACTA]
    assert evaluar(e, plan).objetivos == (0, 20000, 0)


def test_disco_se_cambia_solo_si_difiere_y_medida_se_conserva(ejemplo_pdf):
    a, b = ejemplo_pdf.configuraciones
    b = replace(b, maquina_id="M1")
    e = replace(
        ejemplo_pdf,
        piezas=tuple(Pieza(str(i), "O", "C", "P", 10000) for i in range(3)),
        maquinas=(Maquina("M1", "H01"),),
        configuraciones=(a, b),
    )
    plan = decodificar(e, ((0, 0, 0, 0), (0.1, 0, 0, 0.9), (0.2, 0, 0, 0)))
    contador = Counter(x.tipo for x in plan.eventos)
    assert contador[TipoEvento.CAMBIO_DISCO] == 2
    assert contador[TipoEvento.TRASLADO] == 0
    assert contador[TipoEvento.AJUSTE] == 1
    assert contador[TipoEvento.CARGA] == 1
    assert sum(v.duracion_ms for v in plan.eventos) == 316334
    verificar_plan(e, plan)


def test_recuperar_exacta_no_desplaza_la_barra_actual(ejemplo_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=tuple(
            Pieza(str(i), "O", "C", "P", mm * 100) for i, mm in enumerate((100, 200, 898, 100))
        ),
        inventario=(BarraInventario("01-I1", "P", 100000), BarraInventario("I2", "P", 100000)),
        ofertas=(OfertaCompra("V", "P", 100000, 10000),),
        configuraciones=ejemplo_pdf.configuraciones[:1],
        maquinas=ejemplo_pdf.maquinas[:1],
    )
    plan = decodificar(e, ((0, 0, 0, 0), (0.1, 0.99, 0, 0), (0.2, 0, 0, 0), (0.3, 0, 0, 0)))
    assert [a.barra_id for a in plan.atenciones] == [1, 2, 1, 2]
    assert [v.tipo for v in plan.eventos if v.pieza_id == "2"] == [
        TipoEvento.RECARGA,
        TipoEvento.ENTREGA_EXACTA,
    ]
    assert not any(
        v.tipo in (TipoEvento.CARGA, TipoEvento.RECARGA) for v in plan.eventos if v.pieza_id == "3"
    )
    verificar_plan(e, plan)


def test_recarga_al_volver_a_un_tramo_retirado_en_la_misma_maquina(ejemplo_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=tuple(Pieza(str(i), "O", "C", "P", 10000) for i in range(3)),
        inventario=(BarraInventario("01-I1", "P", 100000), BarraInventario("I2", "P", 100000)),
        configuraciones=ejemplo_pdf.configuraciones[:1],
        maquinas=ejemplo_pdf.maquinas[:1],
    )
    plan = decodificar(e, ((0, 0, 0, 0), (0.1, 0.99, 0, 0), (0.2, 0, 0, 0)))
    assert [v.tipo for v in plan.eventos if v.pieza_id == "2"] == [
        TipoEvento.RECARGA,
        TipoEvento.SUJECION,
        TipoEvento.CORTE,
    ]
    verificar_plan(e, plan)


def test_no_reutilizar_tramo_que_ya_no_cumple_minimo_de_entrada(ejemplo_pdf):
    e = replace(
        ejemplo_pdf,
        piezas=(Pieza("1", "O", "C", "P", 85000), Pieza("2", "O", "C", "P", 10000)),
        inventario=(BarraInventario("01-I1", "P", 100000),),
        configuraciones=(replace(ejemplo_pdf.configuraciones[0], entrada_minima_cmm=15000),),
        maquinas=ejemplo_pdf.maquinas[:1],
    )
    plan = decodificar(e, ((0, 0, 0, 0), (0.1, 0, 0, 0)))
    assert plan.barras[0].restante_cmm == 14800
    assert len(plan.barras) == 2


def test_muchas_claves_validas_producen_planes_completos_y_cotas(ejemplo_pdf):
    rng = random.Random(27)
    refs = calcular_referencias(ejemplo_pdf)
    for _ in range(400):
        claves = tuple(tuple(rng.random() for _ in range(4)) for _ in ejemplo_pdf.piezas)
        plan = decodificar(ejemplo_pdf, claves)
        evaluacion = evaluar(ejemplo_pdf, plan)
        assert evaluacion.costo_centavos <= refs.costo_centavos
        assert evaluacion.tiempo_ms <= refs.tiempo_ms
        assert evaluacion.fragmentacion <= refs.fragmentacion
        # Balance independiente del verificador y del redondeo de los tiempos.
        largos = {p.id: p.longitud_cmm for p in ejemplo_pdf.piezas}
        kerfs = {c.id: c.kerf_cmm for c in ejemplo_pdf.configuraciones}
        for barra in plan.barras:
            atendidas = [a for a in plan.atenciones if a.barra_id == barra.id]
            assert barra.longitud_inicial_cmm == barra.restante_cmm + sum(
                largos[a.pieza_id] + kerfs.get(a.configuracion_id, 0) for a in atendidas
            )


def test_plan_no_acepta_faltantes_eventos_alterados_ni_barras_fantasma(ejemplo_pdf, claves_pdf):
    plan = decodificar(ejemplo_pdf, claves_pdf)
    alteraciones = [
        replace(plan, atenciones=plan.atenciones[:-1]),
        replace(plan, eventos=(replace(plan.eventos[0], duracion_ms=0), *plan.eventos[1:])),
        replace(plan, barras=(replace(plan.barras[0], restante_cmm=-1), *plan.barras[1:])),
        replace(
            plan,
            atenciones=(replace(plan.atenciones[0], configuracion_id="NO"), *plan.atenciones[1:]),
        ),
    ]
    for alterado in alteraciones:
        with pytest.raises(ValueError):
            evaluar(ejemplo_pdf, alterado)


def test_referencia_temporal_incluye_inventario_aunque_catalogo_sea_exacto(ejemplo_pdf):
    pieza = replace(ejemplo_pdf.piezas[0], longitud_cmm=199500)
    e = replace(
        ejemplo_pdf,
        piezas=(pieza,),
        ofertas=(OfertaCompra("V", "P", 199500, 10000),),
        inventario=(BarraInventario("I", "P", 199700),),
        configuraciones=ejemplo_pdf.configuraciones[:1],
        maquinas=ejemplo_pdf.maquinas[:1],
    )
    refs = calcular_referencias(e)
    assert refs.tiempo_ms == 188667
    assert evaluar(e, decodificar(e, ((0, 0, 0, 0),))).objetivos == (0, 43667, 0)
