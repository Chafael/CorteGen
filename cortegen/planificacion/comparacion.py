"""Comparadores del mismo constructor/tiempos/materiales; nunca del modelo histórico."""

import random
from copy import deepcopy
from dataclasses import dataclass

from .constructor import decodificar, filas_desde_vector
from .dominio import BarraInventario, BarraPlan, Plan
from .evaluacion import _evaluar_construido, evaluar
from .evolucion import ArchivoPlanes, Individuo
from .preparacion import preparar_escenario
from .reglas import configuraciones_factibles, fuente_factible, validar_escenario
from .simulacion import EstadoBarra, atender, estaciones_iniciales
from .unidades import entero
from .verificacion import verificar_plan


@dataclass(frozen=True)
class ResultadoComparador:
    archivo: tuple[Individuo, ...]
    evaluaciones: int
    nodos: int = 0
    exhaustivo: bool = False


def busqueda_aleatoria(escenario, presupuesto, semilla):
    contexto = preparar_escenario(escenario)
    entero(presupuesto, "presupuesto", 1)
    rng = random.Random(semilla)
    archivo = ArchivoPlanes()
    for i in range(presupuesto):
        claves = tuple(rng.random() for _ in range(4 * len(escenario.piezas)))
        plan = decodificar(
            escenario, filas_desde_vector(claves, len(escenario.piezas)), contexto=contexto
        )
        archivo.agregar(
            Individuo(i, claves, plan, _evaluar_construido(escenario, plan, contexto), 0)
        )
    for ind in archivo.planes():
        verificar_plan(escenario, ind.plan, contexto=contexto)
    return ResultadoComparador(archivo.planes(), presupuesto)


def _candidatas(escenario, pieza, barras):
    reutilizables = [
        b for b in barras if fuente_factible(escenario, pieza, b.fuente, b.restante_cmm)
    ]
    usadas = {b.fuente.id for b in barras if isinstance(b.fuente, BarraInventario)}
    completas = sorted(
        (
            f
            for f in escenario.inventario + escenario.ofertas
            if f.id not in usadas and fuente_factible(escenario, pieza, f)
        ),
        key=lambda f: f.id,
    )
    return reutilizables, completas


def _configuraciones(escenario, pieza, barra):
    return (
        (None,)
        if pieza.longitud_cmm == barra.restante_cmm
        else configuraciones_factibles(
            escenario, pieza, barra.fuente.perfil_id, barra.restante_cmm, barra.fuente.material_id
        )
    )


def _clave(posicion, cantidad):
    return (posicion + 0.5) / cantidad


def heuristica_determinista(escenario, *, contexto=None):
    """Longitudes descendentes, primera abierta, fuente de menor desembolso, menor kerf."""
    if contexto is None:
        validar_escenario(escenario)
    barras = []
    estaciones = estaciones_iniciales(escenario)
    claves = [[0.0] * 4 for _ in escenario.piezas]
    orden = sorted(
        range(len(escenario.piezas)),
        key=lambda i: (-escenario.piezas[i].longitud_cmm, escenario.piezas[i].id),
    )
    for paso, i in enumerate(orden):
        pieza = escenario.piezas[i]
        reutilizables, completas = _candidatas(escenario, pieza, barras)
        if reutilizables:
            barra = reutilizables[0]
            a, s = _clave(0, len(reutilizables) + 1), 0.0
        else:
            fuente = min(completas, key=lambda f: (getattr(f, "precio_centavos", 0), f.id))
            a, s = _clave(0, 1), _clave(completas.index(fuente), len(completas))
            barra = EstadoBarra(len(barras) + 1, fuente, fuente.longitud_cmm)
            barras.append(barra)
        configs = _configuraciones(escenario, pieza, barra)
        config = min(configs, key=lambda c: (c.kerf_cmm, c.id)) if configs[0] is not None else None
        h = _clave(configs.index(config), len(configs))
        claves[i] = [_clave(paso, len(orden)), a, s, h]
        atender(escenario, pieza, barra, config, estaciones)
    vector = tuple(g for fila in claves for g in fila)
    plan = decodificar(
        escenario, filas_desde_vector(vector, len(escenario.piezas)), contexto=contexto
    )
    evaluacion = (
        _evaluar_construido(escenario, plan, contexto)
        if contexto is not None
        else evaluar(escenario, plan)
    )
    return ResultadoComparador((Individuo(0, vector, plan, evaluacion, 0),), 1)


def enumerar_exacto(escenario, max_piezas=4, max_nodos=200000):
    """Todas las decisiones físicas y secuencias; nunca afirma exactitud al alcanzar un límite.

    Los límites evitan una enumeración inadvertidamente enorme. No se poda por A:
    el archivo final es el frente exacto del estado de estaciones de este escenario.
    """
    validar_escenario(escenario)
    entero(max_piezas, "máximo de piezas", 1)
    entero(max_nodos, "máximo de nodos", 1)
    if len(escenario.piezas) > max_piezas:
        raise ValueError("Instancia demasiado grande para enumeración exacta.")
    archivo = ArchivoPlanes()
    nodos = evaluaciones = 0
    n = len(escenario.piezas)

    def visitar(pendientes, barras, estaciones, atenciones, eventos, claves):
        nonlocal nodos, evaluaciones
        nodos += 1
        if nodos > max_nodos:
            raise ValueError("Límite de nodos alcanzado; no se certifica un frente exacto.")
        if not pendientes:
            plan = Plan(
                tuple(
                    BarraPlan(b.id, b.fuente.id, b.fuente.longitud_cmm, b.restante_cmm)
                    for b in barras
                ),
                tuple(atenciones),
                tuple(eventos),
            )
            vector = tuple(g for fila in claves for g in fila)
            archivo.agregar(Individuo(evaluaciones, vector, plan, evaluar(escenario, plan), 0))
            evaluaciones += 1
            return
        for i in pendientes:
            pieza = escenario.piezas[i]
            reutilizables, completas = _candidatas(escenario, pieza, barras)
            opciones = [
                (b, None, _clave(j, len(reutilizables) + 1), 0.0)
                for j, b in enumerate(reutilizables)
            ]
            opciones += [
                (
                    None,
                    f,
                    _clave(len(reutilizables), len(reutilizables) + 1),
                    _clave(j, len(completas)),
                )
                for j, f in enumerate(completas)
            ]
            for abierta, fuente, a, s in opciones:
                patron = abierta or EstadoBarra(len(barras) + 1, fuente, fuente.longitud_cmm)
                configs = _configuraciones(escenario, pieza, patron)
                for h, config in enumerate(configs):
                    nuevas = deepcopy(barras)
                    if abierta is None:
                        nuevas.append(deepcopy(patron))
                    barra = nuevas[patron.id - 1]
                    puestos = deepcopy(estaciones)
                    atencion, nuevos_eventos = atender(escenario, pieza, barra, config, puestos)
                    genes = [list(f) for f in claves]
                    genes[i] = [_clave(n - len(pendientes), n), a, s, _clave(h, len(configs))]
                    visitar(
                        tuple(j for j in pendientes if j != i),
                        nuevas,
                        puestos,
                        atenciones + [atencion],
                        eventos + list(nuevos_eventos),
                        genes,
                    )

    visitar(
        tuple(range(n)), [], estaciones_iniciales(escenario), [], [], [[0.0] * 4 for _ in range(n)]
    )
    return ResultadoComparador(archivo.planes(), evaluaciones, nodos, True)
