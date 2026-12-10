"""NSGA-II por rango y diversidad; A solo resume el archivo para recomendar."""

import random
import time
from dataclasses import dataclass
from math import isfinite

from cortegen.dominancia import distancia_de_diversidad, domina, ordenar_por_frentes
from cortegen.operadores import cruce_uniforme, mutar

from .constructor import decodificar, filas_desde_vector
from .dominio import Escenario, Evaluacion, Plan, Referencias
from .evaluacion import _evaluar_construido, aptitud, calcular_referencias
from .preparacion import preparar_escenario
from .unidades import entero
from .verificacion import verificar_plan


@dataclass(frozen=True)
class ConfigAG:
    poblacion: int = 100
    generaciones: int = 200
    p_cruce: float = 0.90
    p_mutacion: float | None = None
    semilla: int = 42

    def __post_init__(self):
        entero(self.poblacion, "población", 2)
        entero(self.generaciones, "generaciones")
        entero(self.semilla, "semilla")
        for nombre in ("p_cruce", "p_mutacion"):
            valor = getattr(self, nombre)
            if valor is None and nombre == "p_mutacion":
                continue
            if (
                isinstance(valor, bool)
                or not isinstance(valor, (int, float))
                or not isfinite(valor)
                or not 0 <= valor <= 1
            ):
                raise ValueError(f"{nombre}: probabilidad finita entre 0 y 1.")


@dataclass(frozen=True)
class Individuo:
    id: int
    claves: tuple[float, ...]  # por filas p/a/s/h
    plan: Plan
    evaluacion: Evaluacion
    generacion: int

    @property
    def objetivos(self):
        return self.evaluacion.objetivos


@dataclass(frozen=True)
class Clasificacion:
    rango: int
    distancia: float


@dataclass(frozen=True)
class ResultadoAG:
    escenario: Escenario
    config: ConfigAG
    referencias: Referencias
    poblacion: tuple[Individuo, ...]
    archivo: tuple[Individuo, ...]
    historial: tuple[dict, ...]
    evaluaciones: int
    genes_mutados: int
    p_mutacion_usada: float
    tiempo_computo_s: float
    motivo_parada: str = "presupuesto de generaciones completado"


def firma_fisica(plan: Plan) -> tuple:
    """Barra comercial normalizada por primera apertura; conserva pieza y secuencia.

    Los IDs de apertura del constructor ya son 1..B. Una compra renombrada no
    genera otra firma; una fuente de inventario distinta sí. h inactivo no aparece.
    """
    return (
        tuple((b.fuente_id, b.longitud_inicial_cmm) for b in plan.barras),
        tuple((a.pieza_id, a.barra_id, a.configuracion_id) for a in plan.atenciones),
    )


class ArchivoPlanes:
    """Planes completos no dominados de todas las evaluaciones, sin límite de tres."""

    def __init__(self):
        self._grupos: dict[tuple, dict[tuple, Individuo]] = {}

    def agregar(self, individuo: Individuo) -> None:
        objetivo = individuo.objetivos
        if any(domina(v, objetivo) for v in self._grupos):
            return
        self._grupos = {v: grupo for v, grupo in self._grupos.items() if not domina(objetivo, v)}
        self._grupos.setdefault(objetivo, {}).setdefault(firma_fisica(individuo.plan), individuo)

    def planes(self) -> tuple[Individuo, ...]:
        return tuple(
            sorted(
                (i for grupo in self._grupos.values() for i in grupo.values()), key=lambda i: i.id
            )
        )

    @property
    def vectores(self) -> int:
        return len(self._grupos)

    @property
    def objetivos(self):
        return tuple(self._grupos)


def clasificar(poblacion) -> tuple[Clasificacion, ...]:
    objetivos = [i.objetivos for i in poblacion]
    atributos = [None] * len(poblacion)
    for rango, frente in enumerate(ordenar_por_frentes(objetivos), start=1):
        distancias = distancia_de_diversidad(objetivos, frente)
        for indice in frente:
            atributos[indice] = Clasificacion(rango, distancias[indice])
    return tuple(atributos)


def torneo(poblacion, atributos, rng: random.Random) -> Individuo:
    a, b = rng.sample(range(len(poblacion)), 2)
    # Menor rango; después mayor crowding. La aptitud A no altera el torneo.
    clave_a = (atributos[a].rango, -atributos[a].distancia)
    clave_b = (atributos[b].rango, -atributos[b].distancia)
    if clave_a == clave_b:
        return poblacion[a if rng.random() < 0.5 else b]
    return poblacion[a if clave_a < clave_b else b]


def supervivencia(candidatos, cantidad: int, rng: random.Random) -> tuple[Individuo, ...]:
    objetivos = [i.objetivos for i in candidatos]
    nueva = []
    for frente in ordenar_por_frentes(objetivos):
        if len(frente) <= cantidad - len(nueva):
            nueva.extend(candidatos[i] for i in frente)
        else:
            distancia = distancia_de_diversidad(objetivos, frente)
            indices = list(frente)
            rng.shuffle(indices)
            indices.sort(key=lambda i: -distancia[i])
            nueva.extend(candidatos[i] for i in indices[: cantidad - len(nueva)])
        if len(nueva) == cantidad:
            break
    return tuple(nueva)


def _aptitudes_candidatos(candidatos, referencias):
    """Resumen del conjunto que entrará a supervivencia, sin alterar sus planes."""
    valores = [aptitud(i.evaluacion, referencias) for i in candidatos]
    return {
        "A_mejor_pre_poda": float(max(valores)),
        "A_promedio_pre_poda": float(sum(valores) / len(valores)),
        "A_peor_pre_poda": float(min(valores)),
    }


def _registro(g, poblacion, archivo, atributos, evaluaciones, referencias, aptitudes_candidatos):
    planes = archivo.planes()
    fila = {
        "generacion": g,
        "evaluaciones": evaluaciones,
        "primer_frente": sum(a.rango == 1 for a in atributos),
        "planes_archivados": len(planes),
        "vectores_archivados": archivo.vectores,
        "firmas_poblacion": len({firma_fisica(i.plan) for i in poblacion}),
        "A_archivo": float(
            max(aptitud(Evaluacion(*v), referencias) for v in archivo.objetivos)
        ),
        **aptitudes_candidatos,
    }
    for m, nombre in enumerate(("C", "T", "F")):
        valores = [i.objetivos[m] for i in poblacion]
        fila[f"{nombre}_min"] = min(valores)
        fila[f"{nombre}_promedio"] = sum(valores) / len(valores)
    return fila


def ejecutar_ag(
    escenario: Escenario,
    config: ConfigAG = ConfigAG(),
    al_avanzar=None,
    debe_cancelar=None,
) -> ResultadoAG:
    """P iniciales + P hijos por generación; archivo observa todos, no alimenta torneos.

    A solo se usa para registrar el archivo y los candidatos antes de poda. No altera el RNG,
    torneos, supervivencia ni la parada fija. No se ocultan errores del constructor.
    """
    inicio = time.perf_counter()
    contexto = preparar_escenario(escenario)
    referencias = calcular_referencias(escenario, contexto=contexto)
    rng = random.Random(config.semilla)
    genes = 4 * len(escenario.piezas)
    p_mutacion = 1 / genes if config.p_mutacion is None else config.p_mutacion
    archivo = ArchivoPlanes()
    evaluaciones = genes_mutados = 0

    def nuevo(claves, generacion):
        nonlocal evaluaciones
        plan = decodificar(
            escenario, filas_desde_vector(claves, len(escenario.piezas)), contexto=contexto
        )
        ind = Individuo(
            evaluaciones,
            tuple(claves),
            plan,
            _evaluar_construido(escenario, plan, contexto),
            generacion,
        )
        evaluaciones += 1
        archivo.agregar(ind)
        return ind

    poblacion = tuple(
        nuevo([rng.random() for _ in range(genes)], 0) for _ in range(config.poblacion)
    )
    atributos = clasificar(poblacion)
    historial = [
        _registro(
            0, poblacion, archivo, atributos, evaluaciones, referencias,
            _aptitudes_candidatos(poblacion, referencias),
        )
    ]
    if al_avanzar:
        al_avanzar(0, config.generaciones)
    cancelado = False
    for g in range(1, config.generaciones + 1):
        if debe_cancelar is not None and debe_cancelar():
            cancelado = True
            break
        hijos = []
        while len(hijos) < config.poblacion:
            a = torneo(poblacion, atributos, rng)
            b = torneo(poblacion, atributos, rng)
            if rng.random() < config.p_cruce:
                par = list(cruce_uniforme(a.claves, b.claves, rng))
            else:
                par = [list(a.claves), list(b.claves)]
            if len(hijos) + 2 > config.poblacion:
                par = [rng.choice(par)]  # antes de mutar/evaluar; no hijo extra oculto
            for claves in par:
                genes_mutados += mutar(claves, p_mutacion, rng)
                hijos.append(nuevo(claves, g))
        candidatos = (*poblacion, *hijos)
        aptitudes_candidatos = _aptitudes_candidatos(candidatos, referencias)
        poblacion = supervivencia(candidatos, config.poblacion, rng)
        atributos = clasificar(poblacion)  # recalcular dentro de los supervivientes
        historial.append(
            _registro(g, poblacion, archivo, atributos, evaluaciones, referencias, aptitudes_candidatos)
        )
        if al_avanzar:
            al_avanzar(g, config.generaciones)
    # Verificar todo lo entregado: población final y archivo, sin repetir IDs.
    for ind in {i.id: i for i in (*poblacion, *archivo.planes())}.values():
        verificar_plan(escenario, ind.plan, contexto=contexto)
    return ResultadoAG(
        escenario,
        config,
        referencias,
        poblacion,
        archivo.planes(),
        tuple(historial),
        evaluaciones,
        genes_mutados,
        p_mutacion,
        time.perf_counter() - inicio,
        "cancelado por el usuario; resultados completos hasta la última generación terminada"
        if cancelado
        else "presupuesto de generaciones completado",
    )
