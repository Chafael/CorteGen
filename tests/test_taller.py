"""La línea de tiempo reproduce exactamente el tiempo de cada plan."""
import random

from cortegen.decodificador import decodificar
from cortegen.pedidos import cargar_datos, problema_de_escenario
from cortegen.taller import linea_de_tiempo


def _taller():
    datos = cargar_datos()
    return problema_de_escenario(datos["escenarios"][0], datos["parametros"])


def test_la_animacion_dura_lo_que_dice_el_plan():
    problema = _taller()
    rng = random.Random(1)
    for _ in range(100):
        plan = decodificar(problema, [rng.random() for _ in range(4 * problema.n)])
        barras, eventos = linea_de_tiempo(problema, plan)
        assert abs(eventos[-1]["t1"] - plan.tiempo_ms / 1000) < 1e-6
        assert sum(e["tipo"] == "carga" for e in eventos) == len(plan.barras)
        assert sum(e["tipo"] == "corte" for e in eventos) == plan.cortes
        assert sum(e["tipo"] == "ajuste" for e in eventos) == plan.ajustes
        assert sum(e["tipo"] == "sobrante" for e in eventos) == plan.sobrantes
        assert all(a["t1"] <= b["t0"] + 1e-9 for a, b in zip(eventos, eventos[1:]))
