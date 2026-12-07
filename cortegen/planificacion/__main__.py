"""Decodificar un individuo o buscar planes con NSGA-II sin abrir Streamlit."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .constructor import decodificar
from .entrada_json import (
    claves_desde_dict,
    configuracion_ag_desde_dict,
    escenario_desde_dict,
    leer_documento,
)
from .evaluacion import calcular_referencias, evaluar, puntuar
from .evolucion import PESOS_BASE, ejecutar_ag
from .salidas import exportar_json


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Decodificar p/a/s/h con el modelo rectificado de CorteGen."
    )
    parser.add_argument("escenario", type=Path, help="Escenario JSON o ejecución exportada.")
    parser.add_argument(
        "--optimizar",
        action="store_true",
        help="Buscar con NSGA-II en lugar de decodificar claves fijas.",
    )
    parser.add_argument("--poblacion", type=int)
    parser.add_argument("--generaciones", type=int)
    parser.add_argument("--semilla", type=int)
    args = parser.parse_args(argv)
    try:
        datos = leer_documento(args.escenario)
        escenario = escenario_desde_dict(datos.get("escenario", datos))
        if args.optimizar:
            original = datos.get("config", {})
            if not isinstance(original, dict):
                raise ValueError("config debe ser un objeto JSON.")
            configuracion = dict(original)
            if str(datos.get("motivo_parada", "")).startswith("cancelado"):
                configuracion["generaciones"] = datos["generaciones_completadas"]
            for campo in ("poblacion", "generaciones", "semilla"):
                valor = getattr(args, campo)
                if valor is not None:
                    configuracion[campo] = valor
            pesos = datos.get("pesos_historial", PESOS_BASE)
            if not isinstance(pesos, (tuple, list)):
                raise ValueError("pesos_historial debe ser una lista.")
            resultado = ejecutar_ag(
                escenario, configuracion_ag_desde_dict(configuracion), pesos_historial=pesos
            )
            print(exportar_json(resultado, resultado.pesos_historial).decode("utf-8"))
            return 0
        claves = claves_desde_dict(datos, len(escenario.piezas))
        plan = decodificar(escenario, claves)
        evaluacion = evaluar(escenario, plan)
        referencias = calcular_referencias(escenario)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    salida = {
        "metodo": "decodificacion_determinista",
        "ag_ejecutado": False,
        "unidades": {"longitud": "centesimas_mm", "dinero": "centavos_MXN", "tiempo": "ms"},
        "piezas": [asdict(p) for p in escenario.piezas],
        "evaluacion": asdict(evaluacion),
        "referencias": asdict(referencias),
        "J_recomendacion": str(puntuar(evaluacion, referencias)),
        "plan": asdict(plan),
    }
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
