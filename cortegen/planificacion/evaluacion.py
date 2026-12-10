"""C/T/F, referencias FFD y aptitud A. No selecciona padres ni supervivientes."""

from decimal import Decimal

from .dominio import Escenario, Evaluacion, Plan, Referencias
from .preparacion import preparar_escenario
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
    # Importación local: el comparador reutiliza evaluar; no participa en el AG ni consume RNG.
    from .comparacion import heuristica_determinista

    ffd = heuristica_determinista(escenario, contexto=contexto).archivo[0].evaluacion
    return Referencias(
        ffd.costo_centavos or min(f.precio_centavos for f in escenario.ofertas),
        ffd.tiempo_ms or 1,
        ffd.fragmentacion or 1,
    )


def aptitud(evaluacion: Evaluacion, referencias: Referencias) -> Decimal:
    """A = Π 1/(1 + objetivo/referencia); mayor A recomienda el plan."""
    escalas = (referencias.costo_centavos, referencias.tiempo_ms, referencias.fragmentacion)
    resultado = Decimal(1)
    for valor, referencia in zip(evaluacion.objetivos, escalas):
        resultado *= Decimal(referencia) / (referencia + valor)
    return resultado
