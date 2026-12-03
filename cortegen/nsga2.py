"""Algoritmo genético programado desde cero.

Por defecto usa NSGA-II (Deb, Pratap, Agarwal y Meyarivan, 2002): selección y
supervivencia por frentes de dominancia y distancia de diversidad. Como
alternativa puede seleccionar directamente por la aptitud escalar
A = producto de 1/(1 + x) (módulo aptitud). En los dos modos se calcula la
aptitud de cada individuo y se conserva siempre el de mayor aptitud.

Solo usa `random` de la biblioteca estándar; no depende de bibliotecas de optimización.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

from .aptitud import aptitud, referencias_aptitud
from .decodificador import decodificar
from .dominancia import ArchivoNoDominado, distancia_de_diversidad, ordenar_por_frentes
from .modelo import ErrorDeValidacion, Problema
from .plan import Plan

DOMINANCIA = "dominancia"
APTITUD = "aptitud"


@dataclass
class ConfigAG:
    poblacion: int = 50
    generaciones: int = 200
    p_cruce: float = 0.8
    p_mutacion: float | None = None  # None = 1/(4N): un gen mutado por hijo en promedio
    semilla: int = 42
    seleccion: str = DOMINANCIA      # DOMINANCIA (NSGA-II) o APTITUD

    def validar(self) -> None:
        errores = []
        if not isinstance(self.poblacion, int) or self.poblacion < 3:
            errores.append("La población debe ser un entero mayor o igual a 3.")
        if not isinstance(self.generaciones, int) or self.generaciones < 0:
            errores.append("Las generaciones deben ser un entero no negativo.")
        if not 0 <= self.p_cruce <= 1:
            errores.append("La probabilidad de cruce debe estar entre 0 y 1.")
        if self.p_mutacion is not None and not 0 <= self.p_mutacion <= 1:
            errores.append("La probabilidad de mutación debe estar entre 0 y 1.")
        if not isinstance(self.semilla, int) or self.semilla < 0:
            errores.append("La semilla debe ser un entero no negativo.")
        if self.seleccion not in (DOMINANCIA, APTITUD):
            errores.append("El modo de selección debe ser «dominancia» o «aptitud».")
        if errores:
            raise ErrorDeValidacion(errores)


@dataclass
class Individuo:
    id: int
    claves: list[float]
    plan: Plan
    aptitud: float
    generacion: int          # generación en la que nació
    rango: int = 0           # 1 = primer frente no dominado
    distancia: float = 0.0   # distancia de diversidad dentro de su frente

    @property
    def objetivos(self) -> tuple[int, int, int]:
        return self.plan.objetivos


@dataclass
class ResultadoAG:
    poblacion: list[Individuo]
    historial: list[dict]
    evaluaciones: int
    frente_archivo: list[tuple[int, int, int]]  # no dominados entre TODAS las evaluaciones
    genes_mutados: int
    tiempo_computo_s: float
    motivo_parada: str
    config: ConfigAG
    p_mutacion_usada: float
    referencias: tuple[int, int, int]
    # Para la animación: por generación, (objetivos, rango) de cada individuo,
    # y el plan de mayor aptitud.
    instantaneas: list[list[tuple]] = field(default_factory=list)
    planes_destacados: list[Plan] = field(default_factory=list)


def _torneo(poblacion: list[Individuo], modo: str, rng: random.Random) -> Individuo:
    """Torneo binario.

    Dominancia: gana el de menor rango; si empatan, el de mayor distancia de diversidad.
    Aptitud: gana el de mayor aptitud. Empate completo: al azar.
    """
    a, b = rng.sample(poblacion, 2)
    if modo == APTITUD:
        if a.aptitud != b.aptitud:
            return a if a.aptitud > b.aptitud else b
    else:
        if a.rango != b.rango:
            return a if a.rango < b.rango else b
        if a.distancia != b.distancia:
            return a if a.distancia > b.distancia else b
    return a if rng.random() < 0.5 else b


def cruce_uniforme(a: list[float], b: list[float], rng: random.Random):
    """Cada gen del hijo 1 viene de A o de B con probabilidad 0.5; el hijo 2 recibe el otro."""
    hijo1, hijo2 = [], []
    for x, y in zip(a, b):
        if rng.random() < 0.5:
            hijo1.append(x)
            hijo2.append(y)
        else:
            hijo1.append(y)
            hijo2.append(x)
    return hijo1, hijo2


def mutar(claves: list[float], p_mutacion: float, rng: random.Random) -> int:
    """Reemplaza cada gen por una clave nueva en [0,1) con probabilidad p_mutacion. Devuelve cuántos cambió."""
    cambiados = 0
    for i in range(len(claves)):
        if rng.random() < p_mutacion:
            claves[i] = rng.random()
            cambiados += 1
    return cambiados


def _supervivencia(candidatos: list[Individuo], tamano: int, modo: str, rng: random.Random) -> list[Individuo]:
    """Elige a los `tamano` individuos que pasan a la siguiente generación.

    Siempre clasifica por frentes (para mostrar el rango). En modo dominancia
    conserva frentes completos y, en el último que no cabe entero, los de mayor
    distancia. En modo aptitud conserva a los de mayor aptitud. En los dos se
    garantiza que el individuo de mayor aptitud sobrevive.
    """
    objetivos = [ind.objetivos for ind in candidatos]
    frentes = ordenar_por_frentes(objetivos)
    for rango, frente in enumerate(frentes, start=1):
        distancia = distancia_de_diversidad(objetivos, frente)
        for i in frente:
            candidatos[i].rango = rango
            candidatos[i].distancia = distancia[i]

    # El barajado previo resuelve los empates con el generador sembrado.
    mezclados = list(range(len(candidatos)))
    rng.shuffle(mezclados)
    mejor = max(mezclados, key=lambda i: candidatos[i].aptitud)

    if modo == APTITUD:
        mezclados.sort(key=lambda i: -candidatos[i].aptitud)
        return [candidatos[i] for i in mezclados[:tamano]]

    nueva: list[Individuo] = []
    for frente in frentes:
        if len(nueva) + len(frente) <= tamano:
            nueva.extend(candidatos[i] for i in frente)
        else:
            en_frente = set(frente)
            resto = [i for i in mezclados if i in en_frente]
            resto.sort(key=lambda i: (i != mejor, -candidatos[i].distancia))
            nueva.extend(candidatos[i] for i in resto[: tamano - len(nueva)])
        if len(nueva) == tamano:
            break
    return nueva


def _registro(generacion: int, poblacion: list[Individuo], evaluaciones: int) -> dict:
    n = len(poblacion)
    fila = {"generacion": generacion, "evaluaciones": evaluaciones}
    for nombre, m in (("C", 0), ("F", 1), ("T", 2)):
        valores = [ind.objetivos[m] for ind in poblacion]
        fila[f"{nombre}_min"] = min(valores)
        fila[f"{nombre}_prom"] = sum(valores) / n
    aptitudes = [ind.aptitud for ind in poblacion]
    fila["A_max"] = max(aptitudes)
    fila["A_prom"] = sum(aptitudes) / n
    fila["primer_frente"] = sum(1 for ind in poblacion if ind.rango == 1)
    return fila


def ejecutar_ag(problema: Problema, config: ConfigAG, al_avanzar=None) -> ResultadoAG:
    """Ejecuta el algoritmo genético. La población inicial es la generación 0.

    Presupuesto: P*(G+1) evaluaciones. `al_avanzar(generacion, total)` se llama
    al terminar cada generación (sirve para la barra de progreso).
    """
    config.validar()
    inicio = time.perf_counter()
    rng = random.Random(config.semilla)
    genes = 4 * problema.n
    p_mutacion = 1 / genes if config.p_mutacion is None else config.p_mutacion
    referencias = referencias_aptitud(problema)
    archivo = ArchivoNoDominado()
    siguiente_id = 0
    evaluaciones = 0
    genes_mutados = 0

    def evaluar(claves: list[float], generacion: int) -> Individuo:
        nonlocal siguiente_id, evaluaciones
        plan = decodificar(problema, claves)
        individuo = Individuo(siguiente_id, claves, plan, aptitud(plan.objetivos, referencias), generacion)
        siguiente_id += 1
        evaluaciones += 1
        archivo.agregar(individuo.objetivos)
        return individuo

    poblacion = [evaluar([rng.random() for _ in range(genes)], 0) for _ in range(config.poblacion)]
    poblacion = _supervivencia(poblacion, config.poblacion, config.seleccion, rng)  # asigna rango y distancia
    historial = [_registro(0, poblacion, evaluaciones)]
    instantaneas, destacados = [], []

    def fotografiar() -> None:
        instantaneas.append([(ind.objetivos, ind.rango) for ind in poblacion])
        destacados.append(max(poblacion, key=lambda ind: (ind.aptitud, -ind.id)).plan)

    fotografiar()
    if al_avanzar:
        al_avanzar(0, config.generaciones)

    for generacion in range(1, config.generaciones + 1):
        hijos: list[Individuo] = []
        while len(hijos) < config.poblacion:
            padre_a = _torneo(poblacion, config.seleccion, rng)
            padre_b = _torneo(poblacion, config.seleccion, rng)
            if rng.random() < config.p_cruce:
                claves_1, claves_2 = cruce_uniforme(padre_a.claves, padre_b.claves, rng)
            else:
                claves_1, claves_2 = list(padre_a.claves), list(padre_b.claves)
            for claves in (claves_1, claves_2):
                if len(hijos) < config.poblacion:  # con población impar entra solo el hijo 1
                    genes_mutados += mutar(claves, p_mutacion, rng)
                    hijos.append(evaluar(claves, generacion))
        poblacion = _supervivencia(poblacion + hijos, config.poblacion, config.seleccion, rng)
        historial.append(_registro(generacion, poblacion, evaluaciones))
        fotografiar()
        if al_avanzar:
            al_avanzar(generacion, config.generaciones)

    return ResultadoAG(
        poblacion=poblacion,
        historial=historial,
        evaluaciones=evaluaciones,
        frente_archivo=archivo.frente(),
        genes_mutados=genes_mutados,
        tiempo_computo_s=time.perf_counter() - inicio,
        motivo_parada=f"Se completaron las {config.generaciones} generaciones configuradas.",
        config=config,
        p_mutacion_usada=p_mutacion,
        referencias=referencias,
        instantaneas=instantaneas,
        planes_destacados=destacados,
    )
