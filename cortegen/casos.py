"""Casos límite: situaciones poco comunes que el sistema debe resolver bien.

Cada caso se ejecuta de verdad (validación, algoritmo genético y frente exacto)
y se compara con lo esperado. La interfaz los muestra en la pestaña "Casos
límite" y tests/test_casos.py comprueba que todos pasen.
"""
from __future__ import annotations

from .aptitud import aptitud
from .modelo import ErrorDeValidacion, crear_problema, crear_problema_simple
from .nsga2 import ConfigAG, ejecutar_ag
from .plan import verificar_plan
from .referencias import frente_exacto
from .resultados import triple_legible

DOS_TIPOS = [("B4000", 4000, 400), ("B6000", 6000, 600)]
TUB, ANG = "Tubular 1 in", "Ángulo 1 in"
DOS_ALEACIONES = [("6063-T5", 1), ("6061-T6", 2)]


def _completo(catalogo, inventario, pedido, materiales=DOS_ALEACIONES):
    return dict(materiales=materiales, catalogo=catalogo, inventario=inventario, renglones=pedido)


# esperado: frente exacto en (MXN, tramos, s), "error" si la entrada debe rechazarse,
# o None si solo se exige que el algoritmo coincida con el frente exacto.
CASOS = [
    # Regla de corte.
    dict(nombre="Pieza del tamaño de la barra",
         prueba="Una pieza de 6000 mm sale de una barra de 6000 sin ningún corte ni sobrante.",
         simple=dict(pedido=[(6000, 1)]), esperado=[(600, 0, 30)]),
    dict(nombre="Dos piezas que llenan la barra",
         prueba="3000 + 2997 con un corte de 3 mm ocupan exactamente 6000: un corte y la segunda pieza es el tramo final.",
         simple=dict(pedido=[(3000, 1), (2997, 1)]), esperado=[(600, 0, 60)]),
    dict(nombre="Dos mitades exactas",
         prueba="Dos piezas de 3000 no caben en una barra de 6000 porque el corte consume 3 mm. Se necesitan dos barras.",
         simple=dict(pedido=[(3000, 2)]), esperado=[(800, 2, 120)]),
    dict(nombre="Las mismas mitades sin pérdida por corte",
         prueba="Con pérdida de 0 mm las dos piezas de 3000 sí salen de una barra de 6000, con un solo corte.",
         simple=dict(pedido=[(3000, 2)], perdida=0), esperado=[(600, 0, 60)]),

    # Calidad del material e inventario.
    dict(nombre="Subir de calidad con un retazo",
         prueba="La pieza pide 6063 y en el inventario hay un retazo de 6061 (mejor). Se usa el retazo y no se compra nada.",
         completo=_completo([("T4-63", TUB, "6063-T5", 4000, 400)], [("R1", TUB, "6061-T6", 1000, 1)],
                            [("Cliente", TUB, 700, 1, "6063-T5", 90)]),
         esperado=[(0, 1, 60)]),
    dict(nombre="Nunca bajar de calidad",
         prueba="La pieza pide 6061 y el retazo es de 6063 (peor). Aunque cabe, no se puede usar: hay que comprar 6061.",
         completo=_completo([("T4-61", TUB, "6061-T6", 4000, 560)], [("R1", TUB, "6063-T5", 1000, 1)],
                            [("Cliente", TUB, 700, 1, "6061-T6", 120)]),
         esperado=[(560, 1, 60)]),
    dict(nombre="Comprar una aleación mejor cuando conviene",
         prueba="Dos piezas de 6063 y una de 6061: sale más barato cortar las tres de una sola barra de 6061 que comprar dos barras.",
         completo=_completo([("T4-63", TUB, "6063-T5", 4000, 400), ("T6-63", TUB, "6063-T5", 6000, 600),
                             ("T6-61", TUB, "6061-T6", 6000, 840)], [],
                            [("A", TUB, 1400, 2, "6063-T5", 170), ("B", TUB, 2000, 1, "6061-T6", 300)]),
         esperado=[(840, 1, 100)]),
    dict(nombre="Un solo retazo para dos piezas",
         prueba="Hay un retazo de 1000 mm y dos piezas de 950. El retazo no se usa dos veces; conviene una barra comprada.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600)], [("R1", TUB, "6063-T5", 1000, 1)],
                            [("Cliente", TUB, 950, 2, "6063-T5", 110)]),
         esperado=[(600, 1, 70)]),
    dict(nombre="Dos retazos para dos piezas",
         prueba="Con dos retazos iguales aparece un plan sin compra: cuesta $0 pero deja dos sobrantes y tarda más.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600)], [("R1", TUB, "6063-T5", 1000, 2)],
                            [("Cliente", TUB, 950, 2, "6063-T5", 110)]),
         esperado=[(0, 2, 120), (600, 1, 70)]),
    dict(nombre="Perfiles distintos no se mezclan",
         prueba="Una pieza tubular y una de ángulo nunca comparten barra aunque cabrían juntas por longitud.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600), ("A6-63", ANG, "6063-T5", 6000, 480)], [],
                            [("Cliente", TUB, 1000, 1, "6063-T5", 120), ("Cliente", ANG, 1000, 1, "6063-T5", 100)]),
         esperado=[(1080, 2, 120)]),
    dict(nombre="Piezas de dos clientes en la misma barra",
         prueba="Dos clientes piden 2400 mm del mismo perfil y aleación. Sus piezas comparten una barra de 6000.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600)], [],
                            [("Cliente A", TUB, 2400, 1, "6063-T5", 290), ("Cliente B", TUB, 2400, 1, "6063-T5", 290)]),
         esperado=[(600, 1, 70)]),

    # Entradas inválidas.
    dict(nombre="Pieza sin espacio para el corte",
         prueba="5998 mm no es la barra completa y con los 3 mm del corte pasa de 6000. El pedido se rechaza con un mensaje.",
         simple=dict(pedido=[(5998, 1)]), esperado="error"),
    dict(nombre="Pieza más larga que cualquier barra",
         prueba="Una pieza de 7000 mm no cabe en el catálogo. El pedido se rechaza antes de ejecutar.",
         simple=dict(pedido=[(7000, 1)]), esperado="error"),
    dict(nombre="Aleación pedida que no se vende",
         prueba="La pieza pide 6061 y el catálogo de ese perfil solo tiene 6063. No se puede bajar de calidad: se rechaza.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600)], [],
                            [("Cliente", TUB, 1000, 1, "6061-T6", 150)]),
         esperado="error"),
    dict(nombre="Perfil que no está en el catálogo",
         prueba="Se pide un perfil que no se vende. Se rechaza indicando el renglón.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600)], [],
                            [("Cliente", "Canal U 1 in", 1000, 1, "6063-T5", 150)]),
         esperado="error"),
    dict(nombre="Retazo con una aleación desconocida",
         prueba="Un retazo dice ser de una aleación que no está en la tabla de materiales. Se rechaza.",
         completo=_completo([("T6-63", TUB, "6063-T5", 6000, 600)], [("R1", TUB, "2024-T3", 1000, 1)],
                            [("Cliente", TUB, 1000, 1, "6063-T5", 150)]),
         esperado="error"),
    dict(nombre="Pedido vacío",
         prueba="Sin piezas no hay nada que optimizar. Se avisa en lugar de fallar.",
         simple=dict(pedido=[]), esperado="error"),
    dict(nombre="Cantidad en cero o medida negativa",
         prueba="Los renglones con datos inválidos se señalan uno por uno.",
         simple=dict(pedido=[(1200, 0), (-500, 2)]), esperado="error"),

    # Tamaño del pedido y del catálogo.
    dict(nombre="Una sola pieza",
         prueba="El cromosoma tiene 4 genes. Conviene la barra de 4000 porque es la más barata donde cabe.",
         simple=dict(pedido=[(1500, 1)]), esperado=[(400, 1, 60)]),
    dict(nombre="Medida repetida en dos renglones",
         prueba="900 x 1 y 900 x 2 se consolidan en tres piezas de 900 mm.",
         simple=dict(pedido=[(900, 1), (900, 2)]), piezas=3, esperado=None),
    dict(nombre="Todas las piezas iguales",
         prueba="Ocho piezas de 1500 mm. Con una sola medida cada barra necesita un solo ajuste.",
         simple=dict(pedido=[(1500, 8)]), esperado=None),
    dict(nombre="Catálogo con un solo tipo de barra",
         prueba="Las claves de material y presentación no tienen nada que elegir y el plan sigue siendo válido.",
         simple=dict(pedido=[(2400, 2), (1000, 2)], catalogo=[("B6000", 6000, 600)]), esperado=None),
    dict(nombre="Catálogo con tres longitudes",
         prueba="Se agrega una barra de 3000 mm. La clave de presentación elige entre las longitudes donde cabe cada pieza.",
         simple=dict(pedido=[(2400, 2), (1400, 2), (700, 2)],
                     catalogo=[("B3000", 3000, 300), ("B4000", 4000, 400), ("B6000", 6000, 600)]),
         esperado=None),

    # Parámetros del algoritmo.
    dict(nombre="Cero generaciones",
         prueba="Solo se evalúa la población inicial: P evaluaciones y planes válidos.",
         simple=dict(pedido=[(2400, 2), (1000, 2)]), generaciones=0, esperado=None),
    dict(nombre="Población mínima de 3",
         prueba="El algoritmo funciona con la población más pequeña que se admite.",
         simple=dict(pedido=[(2400, 2), (1000, 2)]), poblacion=3, generaciones=30, esperado=None,
         exige_exacto=False),
    dict(nombre="Sin cruce y sin mutación",
         prueba="Con ambas probabilidades en 0 los hijos son copias: el algoritmo no falla y no mejora más allá de la población inicial.",
         simple=dict(pedido=[(2400, 2), (1000, 2)]), p_cruce=0.0, p_mutacion=0.0, esperado=None,
         exige_exacto=False),
    dict(nombre="Selección por aptitud",
         prueba="El modo que elige padres solo por la aptitud escalar encuentra el plan de mayor aptitud del frente "
                "exacto, aunque puede perder los extremos (por eso el modo por defecto es NSGA-II).",
         simple=dict(pedido=[(2400, 2), (2000, 2), (1000, 2), (500, 2)]), seleccion="aptitud", esperado=None,
         exige_exacto=False, exige_mejor_aptitud=True),
]


def _texto_frente(frente: list[tuple]) -> str:
    return "; ".join(f"C=${c:g}, F={f}, T={t:g} s" for c, f, t in frente)


def construir(caso: dict):
    if "simple" in caso:
        datos = caso["simple"]
        return crear_problema_simple(datos["pedido"], datos.get("catalogo", DOS_TIPOS), datos.get("perdida", 3))
    return crear_problema(**caso["completo"])


def ejecutar_caso(caso: dict) -> dict:
    """Corre un caso y devuelve lo esperado, lo obtenido y si coincide."""
    salida = {"nombre": caso["nombre"], "prueba": caso["prueba"], "plan": None, "problema": None}
    try:
        problema = construir(caso)
    except ErrorDeValidacion as error:
        salida["esperado"] = "Rechazar la entrada" if caso["esperado"] == "error" else "Aceptar la entrada"
        salida["obtenido"] = "Rechazado: " + " ".join(error.errores)
        salida["correcto"] = caso["esperado"] == "error"
        return salida
    if caso["esperado"] == "error":
        salida.update(esperado="Rechazar la entrada", obtenido="La entrada fue aceptada", correcto=False)
        return salida

    config = ConfigAG(
        poblacion=caso.get("poblacion", 30), generaciones=caso.get("generaciones", 60),
        p_cruce=caso.get("p_cruce", 0.8), p_mutacion=caso.get("p_mutacion"), semilla=1,
        seleccion=caso.get("seleccion", "dominancia"),
    )
    resultado = ejecutar_ag(problema, config)
    exacto = [triple_legible(t) for t in frente_exacto(problema)]
    encontrado = [triple_legible(t) for t in resultado.frente_archivo]

    correcto = all(
        all(v for k, v in verificar_plan(problema, ind.plan).items() if k.endswith("_ok"))
        for ind in resultado.poblacion
    )
    correcto = correcto and resultado.evaluaciones == config.poblacion * (config.generaciones + 1)
    if "piezas" in caso:
        correcto = correcto and problema.n == caso["piezas"]
    if caso["esperado"] is not None:
        correcto = correcto and exacto == [tuple(e) for e in caso["esperado"]]
    exige_exacto = caso.get("exige_exacto", config.generaciones > 0)
    if exige_exacto:
        correcto = correcto and encontrado == exacto
    mejor_exacto = max(frente_exacto(problema), key=lambda t: aptitud(t, resultado.referencias))
    mejor_encontrado = max(resultado.poblacion, key=lambda ind: ind.aptitud).objetivos
    if caso.get("exige_mejor_aptitud"):
        correcto = correcto and mejor_encontrado == mejor_exacto

    if exige_exacto:
        salida["esperado"] = "Frente exacto: " + _texto_frente(exacto)
    elif caso.get("exige_mejor_aptitud"):
        salida["esperado"] = "Plan de mayor aptitud del frente exacto: " + _texto_frente([triple_legible(mejor_exacto)])
    else:
        salida["esperado"] = "Planes válidos y presupuesto de evaluaciones respetado"
    salida["obtenido"] = f"{_texto_frente(encontrado)} ({problema.n} piezas, {resultado.evaluaciones} evaluaciones)"
    salida["correcto"] = correcto
    salida["problema"] = problema
    salida["plan"] = max(resultado.poblacion, key=lambda ind: (ind.aptitud, -ind.id)).plan
    return salida


def ejecutar_casos() -> list[dict]:
    return [ejecutar_caso(caso) for caso in CASOS]
