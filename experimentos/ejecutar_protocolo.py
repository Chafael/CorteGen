"""Protocolo de evaluación: compara el algoritmo genético con sus referencias.

Uso, desde la carpeta del proyecto:

    python -m experimentos.ejecutar_protocolo            # protocolo completo (10 semillas)
    python -m experimentos.ejecutar_protocolo --rapido   # 3 semillas, para probar

Métodos comparados, con el mismo presupuesto de evaluaciones:
    AG dominancia   NSGA-II, el modo por defecto
    AG aptitud      el mismo algoritmo seleccionando por la aptitud escalar
    Aleatoria       cromosomas al azar con el mismo decodificador
y como referencias de un solo plan o exactas: First Fit Decreasing y el frente exacto.

Escribe en resultados/:
    protocolo_ejecuciones.csv   una fila por pedido, método y semilla
    protocolo_resumen.json      medianas y rangos por pedido, y diagnóstico de operadores
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from pathlib import Path

from cortegen.aptitud import aptitud
from cortegen.diagnostico import medir_operadores
from cortegen.dominancia import domina
from cortegen.modelo import crear_problema_simple
from cortegen.nsga2 import APTITUD, DOMINANCIA, ConfigAG, ejecutar_ag
from cortegen.pedidos import cargar_datos, generar_pedido_por_total, problema_de_escenario
from cortegen.referencias import (
    MAX_PIEZAS_EXACTO, busqueda_aleatoria, cobertura, first_fit_decreasing, frente_exacto,
)
from cortegen.resultados import triple_legible

CATALOGO_SIMPLE = [("B4000", 4000, 400), ("B6000", 6000, 600)]
PERDIDA_MM = 3
ESCALAMIENTO = [(20, 5), (40, 8), (80, 10)]  # (piezas totales, medidas distintas)
SEMILLA_BASE_PEDIDOS = 20261114
CARPETA = Path(__file__).resolve().parent.parent / "resultados"
METODOS = ("AG dominancia", "AG aptitud", "Aleatoria")


def problemas_del_protocolo() -> list[tuple[str, object]]:
    datos = cargar_datos()
    problemas = [(e["nombre"], problema_de_escenario(e, datos["parametros"])) for e in datos["escenarios"]]
    for piezas, medidas in ESCALAMIENTO:
        renglones = generar_pedido_por_total(
            piezas, medidas, 300, 2500, SEMILLA_BASE_PEDIDOS + piezas, [4000, 6000], PERDIDA_MM,
        )
        problemas.append((f"{piezas} piezas aleatorias ({medidas} medidas)",
                          crear_problema_simple(renglones, CATALOGO_SIMPLE, PERDIDA_MM)))
    return problemas


def mediana_y_rango(valores: list[float]) -> dict:
    return {"mediana": statistics.median(valores), "minimo": min(valores), "maximo": max(valores)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Protocolo de evaluación de CorteGen")
    parser.add_argument("--rapido", action="store_true", help="usa 3 semillas en lugar de 10")
    parser.add_argument("--poblacion", type=int, default=50)
    parser.add_argument("--generaciones", type=int, default=200)
    args = parser.parse_args()
    semillas = range(3) if args.rapido else range(10)
    CARPETA.mkdir(exist_ok=True)

    filas, resumen = [], []
    for nombre, problema in problemas_del_protocolo():
        inicio = time.perf_counter()
        ffd = first_fit_decreasing(problema).objetivos
        exacto = frente_exacto(problema) if problema.n <= MAX_PIEZAS_EXACTO else None
        por_metodo = {m: [] for m in METODOS}
        coberturas = {"AG dominancia sobre aleatoria": [], "Aleatoria sobre AG dominancia": [],
                      "AG dominancia sobre AG aptitud": [], "AG aptitud sobre AG dominancia": []}

        for semilla in semillas:
            corridas = {
                "AG dominancia": ejecutar_ag(problema, ConfigAG(args.poblacion, args.generaciones,
                                                                 semilla=semilla, seleccion=DOMINANCIA)),
                "AG aptitud": ejecutar_ag(problema, ConfigAG(args.poblacion, args.generaciones,
                                                              semilla=semilla, seleccion=APTITUD)),
            }
            referencias = corridas["AG dominancia"].referencias
            evaluaciones = corridas["AG dominancia"].evaluaciones
            aleatoria = busqueda_aleatoria(problema, evaluaciones, semilla)
            frentes = {m: c.frente_archivo for m, c in corridas.items()}
            frentes["Aleatoria"] = aleatoria["frente"]
            tiempos = {m: c.tiempo_computo_s for m, c in corridas.items()}
            tiempos["Aleatoria"] = aleatoria["tiempo_computo_s"]
            coberturas["AG dominancia sobre aleatoria"].append(cobertura(frentes["AG dominancia"], frentes["Aleatoria"]))
            coberturas["Aleatoria sobre AG dominancia"].append(cobertura(frentes["Aleatoria"], frentes["AG dominancia"]))
            coberturas["AG dominancia sobre AG aptitud"].append(cobertura(frentes["AG dominancia"], frentes["AG aptitud"]))
            coberturas["AG aptitud sobre AG dominancia"].append(cobertura(frentes["AG aptitud"], frentes["AG dominancia"]))
            for metodo, frente in frentes.items():
                fila = {
                    "pedido": nombre,
                    "piezas": problema.n,
                    "metodo": metodo,
                    "semilla": semilla,
                    "evaluaciones": evaluaciones,
                    "no_dominados": len(frente),
                    "mejor_aptitud": round(max(aptitud(t, referencias) for t in frente), 6),
                    "menor_C_mxn": min(t[0] for t in frente) / 100,
                    "menor_F": min(t[1] for t in frente),
                    "menor_T_s": min(t[2] for t in frente) / 1000,
                    "supera_a_FFD": any(domina(t, ffd) for t in frente),
                    "fraccion_del_exacto": (
                        "" if exacto is None else len(set(frente) & set(exacto)) / len(exacto)
                    ),
                    "tiempo_computo_s": round(tiempos[metodo], 3),
                }
                filas.append(fila)
                por_metodo[metodo].append(fila)

        bloque = {
            "pedido": nombre,
            "piezas": problema.n,
            "ejecuciones_por_metodo": len(semillas),
            "FFD_C_F_T": list(triple_legible(ffd)),
            "frente_exacto_C_F_T": None if exacto is None else [list(triple_legible(t)) for t in exacto],
            "cobertura": {k: mediana_y_rango(v) for k, v in coberturas.items()},
            "operadores": medir_operadores(problema),
        }
        for metodo, lista in por_metodo.items():
            bloque[metodo] = {
                "mejor_aptitud": mediana_y_rango([f["mejor_aptitud"] for f in lista]),
                "menor_C_mxn": mediana_y_rango([f["menor_C_mxn"] for f in lista]),
                "menor_F": mediana_y_rango([f["menor_F"] for f in lista]),
                "menor_T_s": mediana_y_rango([f["menor_T_s"] for f in lista]),
                "no_dominados": mediana_y_rango([f["no_dominados"] for f in lista]),
                "ejecuciones_que_superan_a_FFD": sum(f["supera_a_FFD"] for f in lista),
                "tiempo_computo_s": mediana_y_rango([f["tiempo_computo_s"] for f in lista]),
            }
            if exacto is not None:
                bloque[metodo]["fraccion_del_exacto"] = mediana_y_rango([f["fraccion_del_exacto"] for f in lista])
                bloque[metodo]["ejecuciones_con_el_exacto_completo"] = sum(f["fraccion_del_exacto"] == 1 for f in lista)
        resumen.append(bloque)

        print(f"\n{nombre}  ({problema.n} piezas, {time.perf_counter() - inicio:.1f} s)")
        print(f"  FFD (C, F, T): {triple_legible(ffd)}")
        for metodo in METODOS:
            b = bloque[metodo]
            linea = (
                f"  {metodo:<14} aptitud {b['mejor_aptitud']['mediana']:.4f}, "
                f"menor C {b['menor_C_mxn']['mediana']:g}, menor F {b['menor_F']['mediana']:g}, "
                f"menor T {b['menor_T_s']['mediana']:g}, planes {b['no_dominados']['mediana']:g}; "
                f"supera a FFD en {b['ejecuciones_que_superan_a_FFD']} de {len(semillas)}"
            )
            if exacto is not None:
                linea += f"; exacto completo en {b['ejecuciones_con_el_exacto_completo']} de {len(semillas)}"
            print(linea)
        for clave, valores in bloque["cobertura"].items():
            print(f"  Cobertura {clave}: {valores['mediana']:.0%}")

    with open(CARPETA / "protocolo_ejecuciones.csv", "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0].keys()))
        escritor.writeheader()
        escritor.writerows(filas)
    with open(CARPETA / "protocolo_resumen.json", "w", encoding="utf-8") as archivo:
        json.dump({
            "configuracion": {
                "poblacion": args.poblacion, "generaciones": args.generaciones,
                "semillas": list(semillas), "metodos": list(METODOS),
            },
            "pedidos": resumen,
        }, archivo, ensure_ascii=False, indent=2)
    print(f"\nResultados guardados en {CARPETA}")


if __name__ == "__main__":
    main()
