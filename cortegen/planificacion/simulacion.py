"""Transiciones locales del taller; el estado pertenece a una sola evaluación."""

from dataclasses import dataclass

from .dominio import (
    Atencion,
    Configuracion,
    Escenario,
    Evento,
    Fuente,
    Pieza,
    TipoEvento,
)
from .reglas import tiempo_corte_ms


@dataclass
class EstadoBarra:
    id: int
    fuente: Fuente
    restante_cmm: int
    estacion_id: str | None = None


@dataclass
class EstadoEstacion:
    disco_id: str | None
    medida_cmm: int | None = None
    barra_id: int | None = None


def estaciones_iniciales(escenario: Escenario) -> dict[str, EstadoEstacion]:
    return {m.id: EstadoEstacion(m.disco_inicial_id) for m in escenario.maquinas}


def atender(
    escenario: Escenario,
    pieza: Pieza,
    barra: EstadoBarra,
    configuracion: Configuracion | None,
    estaciones: dict[str, EstadoEstacion],
    *,
    contexto=None,
) -> tuple[Atencion, tuple[Evento, ...]]:
    """Actualiza barra/estaciones locales y devuelve eventos en orden de ejecución.

    La selección y la comprobación de factibilidad preceden a esta transición.
    No hay azar, E/S, reordenamiento ni cobro de una descarga implícita.
    """
    antes = barra.restante_cmm
    parametros = escenario.parametros
    eventos = []

    def registrar(tipo, ms, maquina_id=None, **cambios):
        estado = estaciones.get(maquina_id or barra.estacion_id)
        disco = estado.disco_id if estado else None
        medida = estado.medida_cmm if estado else None
        colocada = estado.barra_id if estado else None
        eventos.append(
            Evento(
                tipo,
                pieza.id,
                barra.id,
                maquina_id,
                ms,
                disco,
                cambios.get("disco", disco),
                medida,
                cambios.get("medida", medida),
                colocada,
                cambios.get("barra", colocada),
                barra.estacion_id if tipo == TipoEvento.TRASLADO else None,
            )
        )

    if configuracion is None:
        if antes != pieza.longitud_cmm:
            raise ValueError("Una entrega sin corte debe agotar exactamente el tramo.")
        if barra.estacion_id is None:
            registrar(TipoEvento.CARGA, parametros.carga_ms)
        else:
            estacion = estaciones[barra.estacion_id]
            if estacion.barra_id != barra.id:
                # Recuperar para entregar no desplaza otro tramo de la estación.
                registrar(TipoEvento.RECARGA, parametros.recarga_ms)
        recuperar = barra.estacion_id and estaciones[barra.estacion_id].barra_id == barra.id
        registrar(
            TipoEvento.ENTREGA_EXACTA,
            0,
            barra=None
            if recuperar
            else (estaciones[barra.estacion_id].barra_id if barra.estacion_id else None),
        )
        if recuperar:
            estaciones[barra.estacion_id].barra_id = None
        barra.restante_cmm = 0
    else:
        maquina_id = configuracion.maquina_id
        estacion = estaciones[maquina_id]
        if barra.estacion_id is None:
            registrar(TipoEvento.CARGA, parametros.carga_ms, maquina_id, barra=barra.id)
        elif barra.estacion_id != maquina_id:
            anterior = estaciones[barra.estacion_id]
            if anterior.barra_id == barra.id:
                anterior.barra_id = None
            registrar(TipoEvento.TRASLADO, parametros.traslado_ms, maquina_id)
            registrar(TipoEvento.RECARGA, parametros.recarga_ms, maquina_id, barra=barra.id)
        elif estacion.barra_id != barra.id:
            registrar(TipoEvento.RECARGA, parametros.recarga_ms, maquina_id, barra=barra.id)
        estacion.barra_id = barra.id
        barra.estacion_id = maquina_id
        if estacion.disco_id != configuracion.disco_id:
            registrar(
                TipoEvento.CAMBIO_DISCO,
                parametros.cambio_disco_ms,
                maquina_id,
                disco=configuracion.disco_id,
            )
            estacion.disco_id = configuracion.disco_id
        if estacion.medida_cmm != pieza.longitud_cmm:
            registrar(
                TipoEvento.AJUSTE, parametros.ajuste_ms, maquina_id, medida=pieza.longitud_cmm
            )
            estacion.medida_cmm = pieza.longitud_cmm
        perfil = (
            contexto.perfiles[pieza.perfil_id]
            if contexto
            else next(p for p in escenario.perfiles if p.id == pieza.perfil_id)
        )
        registrar(TipoEvento.SUJECION, parametros.sujecion_ms, maquina_id)
        registrar(
            TipoEvento.CORTE,
            contexto.tiempos[perfil.id, configuracion.id]
            if contexto
            else tiempo_corte_ms(perfil, configuracion, escenario),
            maquina_id,
            barra=None if antes == pieza.longitud_cmm + configuracion.kerf_cmm else barra.id,
        )
        barra.restante_cmm -= pieza.longitud_cmm + configuracion.kerf_cmm
        if barra.restante_cmm == 0:
            estacion.barra_id = None
    return Atencion(
        pieza.id, barra.id, configuracion.id if configuracion else None, antes, barra.restante_cmm
    ), tuple(eventos)
