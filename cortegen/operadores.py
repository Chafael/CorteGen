"""Operadores de claves reales compartidos; sin dependencia del modelo del taller."""

import random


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
