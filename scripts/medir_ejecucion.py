"""Medición reproducible; se puede apuntar al checkout anterior con --repo."""

import argparse
import hashlib
import json
import statistics
import sys
import time
from dataclasses import asdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--pedidos", type=int, default=20)
    parser.add_argument("--poblacion", type=int, default=20)
    parser.add_argument("--generaciones", type=int, default=10)
    parser.add_argument("--repeticiones", type=int, default=3)
    args = parser.parse_args()
    if args.repeticiones < 1:
        parser.error("Las repeticiones deben ser positivas.")
    sys.path.insert(0, str(args.repo.resolve()))
    from cortegen.planificacion.entrada_json import cargar_escenario
    from cortegen.planificacion.evolucion import ConfigAG, ejecutar_ag
    from cortegen.planificacion.pedidos import construir_lote, generar_pedidos

    base = cargar_escenario(args.repo / "datos/planificacion/catalogo_variado.json")
    escenario = construir_lote(base, generar_pedidos(base, args.pedidos, 42))
    config = ConfigAG(args.poblacion, args.generaciones)
    tiempos = []
    for _ in range(args.repeticiones):
        inicio = time.perf_counter()
        r = ejecutar_ag(escenario, config)
        tiempos.append(time.perf_counter() - inicio)
    datos = dict(
        poblacion=[asdict(i) for i in r.poblacion],
        archivo=[asdict(i) for i in r.archivo],
        historial=r.historial,
        evaluaciones=r.evaluaciones,
        genes_mutados=r.genes_mutados,
    )
    huella = hashlib.sha256(
        json.dumps(datos, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    print(
        json.dumps(
            dict(
                config=asdict(config),
                pedidos=args.pedidos,
                piezas=len(escenario.piezas),
                tiempos_s=tiempos,
                mediana_s=statistics.median(tiempos),
                huella_resultados=huella,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
