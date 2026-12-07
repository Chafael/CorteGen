"""Ejecutar un cromosoma conocido sin abrir Streamlit ni arrancar el AG."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .constructor import decodificar
from .entrada_json import claves_desde_dict, escenario_desde_dict, leer_documento
from .evaluacion import calcular_referencias, evaluar, puntuar


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Decodificar p/a/s/h con el modelo rectificado de CorteGen."
    )
    parser.add_argument("escenario", type=Path, help="Escenario JSON con claves de un individuo.")
    args = parser.parse_args(argv)
    try:
        datos = leer_documento(args.escenario)
        escenario = escenario_desde_dict(datos)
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
