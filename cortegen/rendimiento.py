"""Casos de rendimiento: demuestran que el sistema da buenos resultados.

Hay 3 casos principales y 7 de respaldo. Cada caso de respaldo justifica a uno
principal desde otro ángulo (otras semillas, otro método de comparación, otra
condición del pedido), para que el buen resultado no dependa de una sola
corrida. Todos se ejecutan de verdad con semillas fijas, y tests/test_rendimiento.py
comprueba que se cumplan.
"""
from __future__ import annotations

import random

from .aptitud import aptitud
from .decodificador import decodificar
from .dominancia import domina
from .modelo import crear_problema, crear_problema_simple
from .nsga2 import APTITUD, DOMINANCIA, ConfigAG, ejecutar_ag
from .pedidos import cargar_datos, generar_pedido, generar_pedido_por_total, problema_de_escenario, tuplas_de_escenario
from .plan import verificar_plan
from .referencias import busqueda_aleatoria, cobertura, first_fit_decreasing, frente_exacto
from .resultados import triple_legible

CATALOGO_SIMPLE = [("B4000", 4000, 400), ("B6000", 6000, 600)]
SEMILLA = 42
NUEVE = [(3500, 1), (3300, 1), (3200, 1), (2800, 1), (1700, 3), (1600, 1), (1200, 1)]


def _pedido_grande(piezas: int, medidas: int):
    """Los mismos pedidos de escalamiento del protocolo de evaluación."""
    renglones = generar_pedido_por_total(piezas, medidas, 300, 2500, 20261114 + piezas, [4000, 6000], 3)
    return crear_problema_simple(renglones, CATALOGO_SIMPLE)


def _taller():
    datos = cargar_datos()
    return datos, problema_de_escenario(datos["escenarios"][0], datos["parametros"])


def _texto(objetivos) -> str:
    costo, sobrantes, tiempo = triple_legible(objetivos)
    return f"${costo:,.0f}, {sobrantes} sobrantes, {tiempo:g} s"


def _mejor_que_ffd(resultado, ffd):
    """Plan del algoritmo que supera a FFD en los tres objetivos; si hay varios, el de mayor aptitud."""
    candidatos = [ind for ind in resultado.poblacion if domina(ind.objetivos, ffd.objetivos)]
    return max(candidatos, key=lambda ind: ind.aptitud) if candidatos else None


def _porcentajes(ffd, plan) -> dict:
    """Cada objetivo del plan como porcentaje del valor de FFD (FFD = 100 %)."""
    return {
        "categorias": ["Costo", "Sobrantes", "Tiempo"],
        "series": {
            "Algoritmo genético": [round(100 * a / b, 1) if b else 0 for a, b in zip(plan.objetivos, ffd.objetivos)],
            "First Fit Decreasing": [100, 100, 100],
        },
        "eje": "% del valor de FFD (menos es mejor)",
    }


# --------------------------------------------------------------------- principales

def p1_pedido_grande() -> dict:
    problema = _pedido_grande(80, 10)
    ffd = first_fit_decreasing(problema)
    resultado = ejecutar_ag(problema, ConfigAG(semilla=SEMILLA))
    mejor = _mejor_que_ffd(resultado, ffd)
    obtenido = (
        f"Algoritmo: {_texto(mejor.objetivos)} contra FFD: {_texto(ffd.objetivos)}, "
        f"en {resultado.tiempo_computo_s:.1f} s de cómputo" if mejor else
        f"Ningún plan superó a FFD ({_texto(ffd.objetivos)})"
    )
    return {
        "correcto": mejor is not None,
        "esperado": "Un plan que gaste menos, deje menos sobrantes y tarde menos que el método sencillo, todo a la vez",
        "obtenido": obtenido,
        "barras": _porcentajes(ffd, mejor.plan) if mejor else None,
        "planes": None,
    }


def p2_taller_con_retazos() -> dict:
    _, problema = _taller()
    ffd = first_fit_decreasing(problema)
    resultado = ejecutar_ag(problema, ConfigAG(semilla=SEMILLA))
    mejor = _mejor_que_ffd(resultado, ffd)
    if mejor is None:
        return {"correcto": False, "esperado": "", "obtenido": "Ningún plan superó a FFD", "barras": None, "planes": None}
    plan = mejor.plan
    sube = sum(1 for b in plan.barras for p in b.piezas if b.fuente.nivel > p.nivel_minimo)
    return {
        "correcto": True,
        "esperado": "Un plan mejor que el método sencillo que aproveche retazos y suba de calidad solo cuando conviene",
        "obtenido": (
            f"Algoritmo: {_texto(plan.objetivos)} contra FFD: {_texto(ffd.objetivos)}. Usa {plan.retazos_usados} "
            f"retazos del inventario y {sube} piezas salen de un aluminio mejor que el pedido, sin gastar más que FFD"
        ),
        "barras": _porcentajes(ffd, plan),
        "planes": (problema, plan, ffd),
    }


def p3_mejor_respuesta_posible() -> dict:
    problema = crear_problema_simple(NUEVE, CATALOGO_SIMPLE)
    exacto = frente_exacto(problema)
    resultado = ejecutar_ag(problema, ConfigAG(semilla=SEMILLA))
    return {
        "correcto": resultado.frente_archivo == exacto,
        "esperado": "Encontrar todos los planes de la mejor respuesta posible: " + "; ".join(_texto(t) for t in exacto),
        "obtenido": "El algoritmo encontró: " + "; ".join(_texto(t) for t in resultado.frente_archivo),
        "barras": None,
        "planes": None,
        "frentes": {"Mejor respuesta posible": exacto, "Algoritmo genético": resultado.frente_archivo},
    }


# ----------------------------------------------------------------------- respaldo

def r1_cualquier_semilla() -> dict:
    problema = _pedido_grande(40, 8)
    ffd = first_fit_decreasing(problema)
    semillas = list(range(5))
    gana, aptitudes = [], []
    for semilla in semillas:
        resultado = ejecutar_ag(problema, ConfigAG(semilla=semilla))
        gana.append(_mejor_que_ffd(resultado, ffd) is not None)
        aptitudes.append(round(max(ind.aptitud for ind in resultado.poblacion), 4))
    return {
        "correcto": all(gana),
        "esperado": "Superar al método sencillo con 5 semillas distintas, no solo con la de la demostración",
        "obtenido": f"Lo superó en {sum(gana)} de 5 semillas (40 piezas)",
        "barras": {
            "categorias": [f"Semilla {s}" for s in semillas],
            "series": {"Algoritmo genético": aptitudes, "First Fit Decreasing": [0.125] * len(semillas)},
            "eje": "Mejor aptitud (más es mejor)",
        },
    }


def r2_contra_el_azar() -> dict:
    problema = _pedido_grande(80, 10)
    ffd = first_fit_decreasing(problema).objetivos
    resultado = ejecutar_ag(problema, ConfigAG(semilla=SEMILLA))
    aleatoria = busqueda_aleatoria(problema, resultado.evaluaciones, SEMILLA)["frente"]
    ag_sobre = cobertura(resultado.frente_archivo, aleatoria)
    azar_sobre = cobertura(aleatoria, resultado.frente_archivo)
    azar_gana_ffd = any(domina(t, ffd) for t in aleatoria)
    return {
        "correcto": ag_sobre == 1 and azar_sobre == 0 and not azar_gana_ffd,
        "esperado": (f"Con el mismo esfuerzo ({resultado.evaluaciones:,} planes probados), superar a todos los planes "
                     "encontrados al azar, que al azar no se supere ninguno del algoritmo y que el azar no le gane a FFD"),
        "obtenido": (f"El algoritmo supera al {ag_sobre:.0%} de los planes al azar; el azar supera al {azar_sobre:.0%} "
                     f"de los del algoritmo; el azar {'sí' if azar_gana_ffd else 'no'} supera a FFD (80 piezas)"),
        "barras": {
            "categorias": ["Algoritmo genético", "Búsqueda al azar", "First Fit Decreasing"],
            "series": {"Mejor aptitud": [
                round(max(aptitud(t, resultado.referencias) for t in resultado.frente_archivo), 4),
                round(max(aptitud(t, resultado.referencias) for t in aleatoria), 4),
                round(aptitud(ffd, resultado.referencias), 4),
            ]},
            "eje": "Mejor aptitud (más es mejor)",
        },
    }


def r3_las_rondas_mejoran() -> dict:
    problema = _pedido_grande(40, 8)
    pocas = ejecutar_ag(problema, ConfigAG(generaciones=20, semilla=SEMILLA))
    muchas = ejecutar_ag(problema, ConfigAG(generaciones=200, semilla=SEMILLA))
    maximos = [h["A_max"] for h in muchas.historial]
    nunca_baja = all(b >= a for a, b in zip(maximos, maximos[1:]))
    return {
        "correcto": muchas.historial[-1]["A_max"] > pocas.historial[-1]["A_max"] and nunca_baja,
        "esperado": "Que más rondas den mejor aptitud y que la mejor aptitud nunca baje de una ronda a otra",
        "obtenido": (f"20 rondas: {pocas.historial[-1]['A_max']:.4f}; 200 rondas: {muchas.historial[-1]['A_max']:.4f}; "
                     f"la mejor aptitud {'nunca bajó' if nunca_baja else 'bajó en algún momento'} (40 piezas)"),
        "barras": {
            "categorias": ["Ronda 0", "20 rondas", "200 rondas"],
            "series": {"Mejor aptitud": [round(maximos[0], 4), round(pocas.historial[-1]["A_max"], 4),
                                         round(maximos[-1], 4)]},
            "eje": "Mejor aptitud (más es mejor)",
        },
    }


def r4_los_retazos_ahorran() -> dict:
    datos, con_inventario = _taller()
    tuplas = tuplas_de_escenario(datos["escenarios"][0])
    sin_inventario = crear_problema(tuplas["materiales"], tuplas["catalogo"], [], tuplas["renglones"])
    costo_con = min(t[0] for t in ejecutar_ag(con_inventario, ConfigAG(semilla=SEMILLA)).frente_archivo)
    costo_sin = min(t[0] for t in ejecutar_ag(sin_inventario, ConfigAG(semilla=SEMILLA)).frente_archivo)
    return {
        "correcto": costo_con < costo_sin,
        "esperado": "Que el mismo pedido cueste menos cuando el programa puede usar los retazos guardados",
        "obtenido": (f"Sin retazos: ${costo_sin / 100:,.0f}; con retazos: ${costo_con / 100:,.0f}; "
                     f"ahorro de ${(costo_sin - costo_con) / 100:,.0f} en el taller de 20 piezas"),
        "barras": {
            "categorias": ["Sin retazos", "Con retazos"],
            "series": {"Costo mínimo encontrado (MXN)": [costo_sin / 100, costo_con / 100]},
            "eje": "MXN (menos es mejor)",
        },
    }


def r5_reglas_siempre() -> dict:
    _, problema = _taller()
    rng = random.Random(SEMILLA)
    planes = 1000
    validos = 0
    for _ in range(planes):
        plan = decodificar(problema, [rng.random() for _ in range(4 * problema.n)])
        chequeo = verificar_plan(problema, plan)
        validos += all(v for k, v in chequeo.items() if k.endswith("_ok"))
    return {
        "correcto": validos == planes,
        "esperado": ("Que en 1,000 planes armados al azar ninguno baje de calidad, mezcle perfiles, use retazos de más, "
                     "pierda piezas o descuadre el material"),
        "obtenido": f"{validos:,} de {planes:,} planes cumplen las 6 comprobaciones (taller de 20 piezas)",
        "barras": None,
    }


def r6_pedidos_chicos_al_azar() -> dict:
    datos = cargar_datos()
    tuplas = tuplas_de_escenario(datos["escenarios"][0])
    aciertos, tamanos = 0, []
    for semilla in range(5):
        renglones = generar_pedido(tuplas["materiales"], tuplas["catalogo"], 3, 300, 2500, 1, 3, 2, 130, semilla, 3)
        problema = crear_problema(tuplas["materiales"], tuplas["catalogo"], tuplas["inventario"], renglones)
        tamanos.append(problema.n)
        aciertos += ejecutar_ag(problema, ConfigAG(semilla=SEMILLA)).frente_archivo == frente_exacto(problema)
    return {
        "correcto": aciertos == 5,
        "esperado": ("Encontrar la mejor respuesta posible en 5 pedidos chicos generados al azar, con dos perfiles, "
                     "dos calidades y retazos"),
        "obtenido": f"La encontró completa en {aciertos} de 5 pedidos (de {min(tamanos)} a {max(tamanos)} piezas)",
        "barras": None,
    }


def r7_conserva_alternativas() -> dict:
    problema = crear_problema_simple(NUEVE, CATALOGO_SIMPLE)
    exacto = set(frente_exacto(problema))
    semillas = range(5)
    completos = {}
    for modo in (DOMINANCIA, APTITUD):
        completos[modo] = sum(
            set(ejecutar_ag(problema, ConfigAG(semilla=s, seleccion=modo)).frente_archivo) == exacto
            for s in semillas
        )
    return {
        "correcto": completos[DOMINANCIA] == 5 and completos[DOMINANCIA] > completos[APTITUD],
        "esperado": ("Que la selección por dominancia (NSGA-II) encuentre todas las alternativas en las 5 semillas "
                     "y más veces que la selección solo por aptitud"),
        "obtenido": (f"Por dominancia: {completos[DOMINANCIA]} de 5 semillas; solo por aptitud: "
                     f"{completos[APTITUD]} de 5 (9 piezas)"),
        "barras": {
            "categorias": ["NSGA-II (dominancia)", "Solo aptitud"],
            "series": {"Semillas con todas las alternativas": [completos[DOMINANCIA], completos[APTITUD]]},
            "eje": "Semillas de 5 (más es mejor)",
        },
    }


CASOS = [
    dict(id="P1", tipo="Principal", respalda=None, nombre="Pedido grande de 80 piezas",
         demuestra="Con un pedido grande, el programa encuentra un plan que gana al método sencillo en los tres objetivos.",
         funcion=p1_pedido_grande),
    dict(id="P2", tipo="Principal", respalda=None, nombre="Taller con retazos y dos calidades",
         demuestra="En el escenario completo (dos clientes, dos perfiles, dos aleaciones y retazos) el plan es mejor "
                   "que el método sencillo y aprovecha lo que ya hay en el taller.",
         funcion=p2_taller_con_retazos),
    dict(id="P3", tipo="Principal", respalda=None, nombre="La mejor respuesta posible",
         demuestra="En un pedido donde se puede calcular la respuesta perfecta, el programa la encuentra completa.",
         funcion=p3_mejor_respuesta_posible),
    dict(id="R1", tipo="Respaldo", respalda="P1", nombre="Funciona con cualquier semilla",
         demuestra="El buen resultado no depende de la semilla de la demostración.", funcion=r1_cualquier_semilla),
    dict(id="R2", tipo="Respaldo", respalda="P1", nombre="No es suerte: contra probar al azar",
         demuestra="Probar planes al azar con el mismo esfuerzo no alcanza; la mejora viene de la evolución.",
         funcion=r2_contra_el_azar),
    dict(id="R3", tipo="Respaldo", respalda="P1", nombre="Las rondas sí mejoran el resultado",
         demuestra="Cada ronda de mezcla y mejora aporta, y el mejor plan nunca se pierde.", funcion=r3_las_rondas_mejoran),
    dict(id="R4", tipo="Respaldo", respalda="P2", nombre="Los retazos ahorran dinero",
         demuestra="Usar el inventario es una ventaja real, no un adorno del modelo.", funcion=r4_los_retazos_ahorran),
    dict(id="R5", tipo="Respaldo", respalda="P2", nombre="Las reglas se cumplen siempre",
         demuestra="El ahorro no viene de romper reglas: ningún plan baja de calidad ni gasta retazos de más.",
         funcion=r5_reglas_siempre),
    dict(id="R6", tipo="Respaldo", respalda="P3", nombre="También en pedidos chicos al azar",
         demuestra="Encontrar la respuesta perfecta no fue casualidad de un pedido elegido a mano.",
         funcion=r6_pedidos_chicos_al_azar),
    dict(id="R7", tipo="Respaldo", respalda="P3", nombre="NSGA-II conserva todas las alternativas",
         demuestra="La forma de elegir padres es la razón de que aparezcan todos los planes de la respuesta perfecta.",
         funcion=r7_conserva_alternativas),
]


def ejecutar_caso(caso: dict) -> dict:
    resultado = caso["funcion"]()
    return {**{k: v for k, v in caso.items() if k != "funcion"}, **resultado}


def ejecutar_casos(al_avanzar=None) -> list[dict]:
    salida = []
    for numero, caso in enumerate(CASOS, start=1):
        salida.append(ejecutar_caso(caso))
        if al_avanzar:
            al_avanzar(numero, len(CASOS))
    return salida
