"""C/T/F, escalas previas y J posterior. No selecciona padres ni supervivientes."""

from decimal import ROUND_HALF_UP, Decimal

from .dominio import Escenario, Evaluacion, Plan, Referencias
from .reglas import (
    configuraciones_factibles,
    fuente_factible,
    tiempo_corte_ms,
    validar_escenario,
)
from .unidades import decimal_finito
from .verificacion import verificar_plan


def evaluar(escenario: Escenario, plan: Plan) -> Evaluacion:
    verificar_plan(escenario, plan)
    precios = {f.id: f.precio_centavos for f in escenario.ofertas}
    parametros = escenario.parametros
    fragmentacion = sum(
        parametros.penalizacion_pequeno
        if 0 < b.restante_cmm < parametros.umbral_remanente_cmm
        else parametros.penalizacion_largo
        if b.restante_cmm > 0
        else 0
        for b in plan.barras
    )
    return Evaluacion(
        sum(precios.get(b.fuente_id, 0) for b in plan.barras),
        sum(e.duracion_ms for e in plan.eventos),
        fragmentacion,
    )


def calcular_referencias(escenario: Escenario) -> Referencias:
    validar_escenario(escenario)
    parametros = escenario.parametros
    envolvente_ms = (
        max(parametros.carga_ms, parametros.recarga_ms)
        + parametros.ajuste_ms
        + parametros.sujecion_ms
        + parametros.traslado_ms
        + parametros.cambio_disco_ms
    )
    perfiles = {p.id: p for p in escenario.perfiles}
    costo = tiempo = 0
    for pieza in escenario.piezas:
        costo += max(
            f.precio_centavos for f in escenario.ofertas if fuente_factible(escenario, pieza, f)
        )
        tiempos = [
            tiempo_corte_ms(perfiles[pieza.perfil_id], c, escenario)
            for f in escenario.inventario + escenario.ofertas
            if fuente_factible(escenario, pieza, f)
            for c in configuraciones_factibles(
                escenario, pieza, f.perfil_id, f.longitud_cmm, f.material_id
            )
        ]
        tiempo += envolvente_ms + max(tiempos, default=0)
    return Referencias(
        costo,
        tiempo,
        len(escenario.piezas) * max(parametros.penalizacion_largo, parametros.penalizacion_pequeno),
    )


def puntuar(
    evaluacion: Evaluacion,
    referencias: Referencias,
    pesos: tuple[Decimal, Decimal, Decimal] = (Decimal("0.50"), Decimal("0.30"), Decimal("0.20")),
) -> Decimal:
    """J redondeado a 12 decimales. Menor es preferible para recomendar después."""
    if len(pesos) != 3:
        raise ValueError("Se requieren tres pesos en orden C/T/F.")
    valores = tuple(decimal_finito(p, "peso") for p in pesos)
    if any(p < 0 for p in valores) or sum(valores) != 1:
        raise ValueError("Los pesos deben ser no negativos y sumar uno.")
    resultados = evaluacion.objetivos
    escalas = (referencias.costo_centavos, referencias.tiempo_ms, referencias.fragmentacion)
    j = sum(p * Decimal(v) / r for p, v, r in zip(valores, resultados, escalas))
    return j.quantize(Decimal("0.000000000001"), rounding=ROUND_HALF_UP)
