"""C/T/F, escalas previas y J posterior. No selecciona padres ni supervivientes."""

from decimal import ROUND_HALF_UP, Decimal

from .dominio import Escenario, Evaluacion, Plan, Referencias
from .preparacion import preparar_escenario
from .unidades import decimal_finito
from .verificacion import verificar_plan


def evaluar(escenario: Escenario, plan: Plan, *, contexto=None) -> Evaluacion:
    contexto = preparar_escenario(escenario, contexto)
    verificar_plan(escenario, plan, contexto=contexto)
    return _evaluar_construido(escenario, plan, contexto)


def _evaluar_construido(escenario, plan, contexto):
    """Solo para planes recién construidos; las entradas externas siempre se verifican."""
    precios = contexto.precios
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


def calcular_referencias(escenario: Escenario, *, contexto=None) -> Referencias:
    contexto = preparar_escenario(escenario, contexto)
    parametros = escenario.parametros
    envolvente_ms = (
        max(parametros.carga_ms, parametros.recarga_ms)
        + parametros.ajuste_ms
        + parametros.sujecion_ms
        + parametros.traslado_ms
        + parametros.cambio_disco_ms
    )
    costo = tiempo = 0
    for pieza in escenario.piezas:
        costo += max(
            f.precio_centavos for f in contexto.completas[pieza.id] if f.id in contexto.precios
        )
        tiempos = [
            contexto.tiempos[pieza.perfil_id, c.id]
            for f in contexto.completas[pieza.id]
            for c in contexto.configuraciones(pieza.id, f.material_id, f.longitud_cmm)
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
