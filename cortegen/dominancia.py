"""Comparación por dominancia de Pareto, común al algoritmo genético y a las referencias."""
from __future__ import annotations

INFINITO = float("inf")


def domina(a: tuple, b: tuple) -> bool:
    """a domina a b si no es peor en ningún objetivo y es estrictamente mejor en alguno."""
    return a != b and all(x <= y for x, y in zip(a, b))


class ArchivoNoDominado:
    """Guarda los vectores no dominados entre todo lo que se le agrega."""

    def __init__(self) -> None:
        self.puntos: set[tuple] = set()

    def agregar(self, punto: tuple) -> None:
        if punto in self.puntos or any(domina(q, punto) for q in self.puntos):
            return
        self.puntos = {q for q in self.puntos if not domina(punto, q)}
        self.puntos.add(punto)

    def frente(self) -> list[tuple]:
        return sorted(self.puntos)


def ordenar_por_frentes(objetivos: list[tuple]) -> list[list[int]]:
    """Clasificación rápida por no dominancia (Deb y otros, 2002). Devuelve índices por frente."""
    n = len(objetivos)
    dominados_por = [[] for _ in range(n)]  # a quiénes domina cada uno
    contador = [0] * n                      # cuántos lo dominan
    for i in range(n):
        for j in range(i + 1, n):
            if domina(objetivos[i], objetivos[j]):
                dominados_por[i].append(j)
                contador[j] += 1
            elif domina(objetivos[j], objetivos[i]):
                dominados_por[j].append(i)
                contador[i] += 1
    frentes = [[i for i in range(n) if contador[i] == 0]]
    while frentes[-1]:
        siguiente = []
        for i in frentes[-1]:
            for j in dominados_por[i]:
                contador[j] -= 1
                if contador[j] == 0:
                    siguiente.append(j)
        frentes.append(siguiente)
    return frentes[:-1]


def distancia_de_diversidad(objetivos: list[tuple], frente: list[int]) -> dict[int, float]:
    """Crowding distance normalizada por el rango de cada objetivo dentro del frente.

    Un objetivo constante aporta cero. Los extremos de un objetivo no constante
    reciben distancia infinita para conservarlos.
    """
    distancia = {i: 0.0 for i in frente}
    for m in range(len(objetivos[frente[0]])):
        ordenados = sorted(frente, key=lambda i: objetivos[i][m])
        minimo, maximo = objetivos[ordenados[0]][m], objetivos[ordenados[-1]][m]
        if maximo == minimo:
            continue
        distancia[ordenados[0]] = distancia[ordenados[-1]] = INFINITO
        for pos in range(1, len(ordenados) - 1):
            anterior = objetivos[ordenados[pos - 1]][m]
            posterior = objetivos[ordenados[pos + 1]][m]
            distancia[ordenados[pos]] += (posterior - anterior) / (maximo - minimo)
    return distancia
