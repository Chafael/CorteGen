"""El Taller 3D recibe un plan que se corta tal cual, con la regla del modelo."""
import json
import random
from pathlib import Path

from cortegen.decodificador import decodificar
from cortegen.pedidos import cargar_datos, problema_de_escenario
from cortegen.referencias import first_fit_decreasing
from cortegen.taller3d import datos_3d, html_taller3d

RAIZ = Path(__file__).resolve().parent.parent


def _taller():
    datos = cargar_datos()
    return problema_de_escenario(datos["escenarios"][0], datos["parametros"])


def _cortar_como_el_visor(barra, perdida):
    """Repite en Python lo que hace la animación: corta cada pieza en orden desde la izquierda."""
    usado = 0
    for pieza in barra["piezas"]:
        restante = barra["longitud"] - usado
        largo = pieza["longitud"]
        assert largo == restante or largo + perdida <= restante  # cabe(l, r, k)
        usado += largo + (0 if largo == restante else perdida)
    return barra["longitud"] - usado


def test_cortar_todo_el_plan_deja_los_sobrantes_del_plan():
    problema = _taller()
    rng = random.Random(3)
    planes = [first_fit_decreasing(problema)]
    planes += [decodificar(problema, [rng.random() for _ in range(4 * problema.n)]) for _ in range(60)]
    for plan in planes:
        datos = datos_3d(problema, plan, "prueba")
        restos = [_cortar_como_el_visor(b, datos["perdida"]) for b in datos["barras"]]
        assert restos == [b.sobrante_mm for b in plan.barras]
        assert sum(r > 0 for r in restos) == plan.sobrantes
        assert sum(len(b["piezas"]) for b in datos["barras"]) == problema.n
        # Cada pieza lleva el color de su medida, el mismo de la leyenda.
        colores = {m["medida"]: m["color"] for m in datos["medidas"]}
        assert all(p["color"] == colores[p["longitud"]] for b in datos["barras"] for p in b["piezas"])


def test_la_pagina_lleva_los_datos_y_three_js_local():
    problema = _taller()
    pagina = html_taller3d(datos_3d(problema, first_fit_decreasing(problema), "FFD"))
    assert "__DATOS__" not in pagina
    json.loads(pagina.split("const DATOS = ")[1].split(";\nconst K")[0])
    for ruta in ("static/three/three.module.js", "static/three/three.core.js",
                 "static/three/addons/controls/OrbitControls.js", "static/three/LICENSE.txt"):
        assert (RAIZ / ruta).is_file(), ruta
    assert '"/app/static/three/three.module.js"' in pagina
