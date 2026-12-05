"""Selección de los planes que se muestran, hoja de corte, informe y exportaciones."""
from __future__ import annotations

import csv
import io

from . import __version__
from .modelo import Problema
from .nsga2 import Individuo, ResultadoAG
from .plan import Plan, firma_fisica, informe_economico, operaciones, verificar_plan


def mxn(centavos: float) -> float:
    return centavos / 100


def segundos(milisegundos: float) -> float:
    return milisegundos / 1000


def triple_legible(objetivos: tuple) -> tuple[float, int, float]:
    """(centavos, tramos, ms) -> (MXN, tramos, s)."""
    return (mxn(objetivos[0]), objetivos[1], segundos(objetivos[2]))


def seleccionar_tres(poblacion: list[Individuo], cantidad: int = 3) -> list[dict]:
    """Elige individuos reales de la población final.

    El primero es el de mayor aptitud (plan recomendado). Los demás siguen el
    orden de rango ascendente, distancia de diversidad descendente e
    identificador. Primero se buscan planes con otros valores de (C, F, T);
    después, planes físicos distintos aunque empaten en valores. Si no
    alcanzan, se completa con repetidos y se marcan.
    """
    mejor = max(poblacion, key=lambda ind: (ind.aptitud, -ind.id))
    resto = sorted((i for i in poblacion if i is not mejor), key=lambda i: (i.rango, -i.distancia, i.id))
    elegidos = [{"individuo": mejor, "repetido": False}]
    firmas = {firma_fisica(mejor.plan)}
    valores = {mejor.objetivos}
    for exigir_valores_nuevos in (True, False):
        for individuo in resto:
            if len(elegidos) == cantidad:
                break
            firma = firma_fisica(individuo.plan)
            if firma in firmas or (exigir_valores_nuevos and individuo.objetivos in valores):
                continue
            firmas.add(firma)
            valores.add(individuo.objetivos)
            elegidos.append({"individuo": individuo, "repetido": False})
    ya = {id(e["individuo"]) for e in elegidos}
    for individuo in resto:
        if len(elegidos) == cantidad:
            break
        if id(individuo) not in ya:
            elegidos.append({"individuo": individuo, "repetido": True})
    return elegidos


def fila_resumen(etiqueta: str, plan: Plan, aptitud: float | None = None, rango=None, repetido=None) -> dict:
    fila = {"Plan": etiqueta}
    if aptitud is not None:
        fila["Aptitud A"] = round(aptitud, 4)
    fila.update({
        "Costo C (MXN)": mxn(plan.costo_centavos),
        "Sobrantes F (tramos)": plan.sobrantes,
        "Tiempo T (s)": segundos(plan.tiempo_ms),
        "Barras compradas": plan.barras_compradas,
        "Retazos usados": plan.retazos_usados,
        "Cortes": plan.cortes,
        "Ajustes": plan.ajustes,
        "Sobrantes disponibles (mm)": ", ".join(str(s) for s in plan.longitudes_sobrantes) or "ninguno",
    })
    if rango is not None:
        fila["Rango"] = rango
    if repetido is not None:
        fila["Plan repetido"] = "sí" if repetido else "no"
    return fila


def tabla_barras(plan: Plan) -> list[dict]:
    return [{
        "Barra": b.id_barra,
        "Fuente": b.fuente.id,
        "Origen": b.fuente.origen,
        "Perfil": b.fuente.perfil,
        "Aleación": b.fuente.aleacion,
        "Longitud (mm)": b.fuente.longitud_mm,
        "Precio (MXN)": mxn(b.fuente.precio_centavos),
        "Piezas en orden de corte (mm)": ", ".join(str(p.longitud_mm) for p in b.piezas),
        "Cortes": b.cortes,
        "Ajustes": b.ajustes,
        "Pérdida (mm)": b.perdida_mm,
        "Sobrante (mm)": b.sobrante_mm,
        "Tiempo (s)": segundos(b.tiempo_ms),
    } for b in plan.barras]


def hoja_de_corte(plan: Plan) -> list[dict]:
    """Una fila por pieza: de qué barra sale, en qué posición y para qué cliente."""
    filas = []
    for b in plan.barras:
        for posicion, p in enumerate(b.piezas, start=1):
            sin_corte = b.ultima_sin_corte and posicion == len(b.piezas)
            filas.append({
                "Barra": b.id_barra,
                "Fuente": b.fuente.id,
                "Origen": b.fuente.origen,
                "Aleación de la barra": b.fuente.aleacion,
                "Posición": posicion,
                "Pieza": p.id_pieza,
                "Cliente": p.cliente,
                "Perfil": p.perfil,
                "Medida (mm)": p.longitud_mm,
                "Aleación mínima pedida": p.aleacion_minima,
                "Sube de calidad": "sí" if b.fuente.nivel > p.nivel_minimo else "no",
                "Requiere corte": "no" if sin_corte else "sí",
            })
    return filas


def tabla_informe(problema: Problema, plan: Plan) -> list[dict]:
    inf = informe_economico(problema, plan)
    filas = [{"Concepto": f"Ingreso de {cliente}", "Importe (MXN)": mxn(valor)}
             for cliente, valor in inf["ingreso_por_cliente"].items()]
    filas += [
        {"Concepto": "Ingreso total del pedido", "Importe (MXN)": mxn(inf["ingreso"])},
        {"Concepto": f"Material comprado ({inf['barras_compradas']} barras; "
                     f"{inf['retazos_usados']} retazos del inventario sin costo)", "Importe (MXN)": -mxn(inf["material"])},
        {"Concepto": f"Uso de maquinaria ({segundos(plan.tiempo_ms):g} s a "
                     f"${mxn(problema.tarifa_maquina_centavos_h):,.2f} por hora)", "Importe (MXN)": -mxn(inf["maquinaria"])},
        {"Concepto": "Utilidad", "Importe (MXN)": mxn(inf["utilidad"])},
    ]
    return filas


def plan_a_dict(problema: Problema, plan: Plan) -> dict:
    inf = informe_economico(problema, plan)
    return {
        "C_mxn": mxn(plan.costo_centavos),
        "F_tramos": plan.sobrantes,
        "T_s": segundos(plan.tiempo_ms),
        "cortes": plan.cortes,
        "ajustes": plan.ajustes,
        "perdida_por_cortes_mm": plan.perdida_mm,
        "sobrantes_disponibles_mm": plan.longitudes_sobrantes,
        "informe_mxn": {
            "ingreso_por_cliente": {k: mxn(v) for k, v in inf["ingreso_por_cliente"].items()},
            "ingreso": mxn(inf["ingreso"]),
            "material": mxn(inf["material"]),
            "maquinaria": mxn(inf["maquinaria"]),
            "utilidad": mxn(inf["utilidad"]),
        },
        "barras": [{
            "id_barra": b.id_barra,
            "fuente": b.fuente.id,
            "origen": b.fuente.origen,
            "perfil": b.fuente.perfil,
            "aleacion": b.fuente.aleacion,
            "longitud_inicial_mm": b.fuente.longitud_mm,
            "precio_mxn": mxn(b.fuente.precio_centavos),
            "piezas_en_orden": [{"id_pieza": p.id_pieza, "cliente": p.cliente, "longitud_mm": p.longitud_mm}
                                for p in b.piezas],
            "ultima_pieza_sin_corte": b.ultima_sin_corte,
            "cortes": b.cortes,
            "ajustes": b.ajustes,
            "perdida_mm": b.perdida_mm,
            "sobrante_mm": b.sobrante_mm,
            "operaciones": operaciones(b),
        } for b in plan.barras],
    }


def exportar_json(problema: Problema, resultado: ResultadoAG, tres: list[dict], comparacion: dict) -> dict:
    """Entrada, configuración y resultados de una ejecución, listos para guardar como JSON."""
    return {
        "programa": {"nombre": "CorteGen", "version": __version__},
        "entrada": {
            "materiales": [{"aleacion": a, "nivel": n} for a, n in problema.materiales.items()],
            "fuentes": [{
                "id": f.id, "origen": f.origen, "perfil": f.perfil, "aleacion": f.aleacion,
                "longitud_mm": f.longitud_mm, "precio_mxn": mxn(f.precio_centavos), "existencias": f.existencias,
            } for f in problema.fuentes],
            "piezas": [{
                "id_pieza": p.id_pieza, "cliente": p.cliente, "perfil": p.perfil, "longitud_mm": p.longitud_mm,
                "aleacion_minima": p.aleacion_minima, "precio_venta_mxn": mxn(p.precio_venta_centavos),
            } for p in problema.piezas],
            "perdida_por_corte_mm": problema.perdida_corte_mm,
            "tiempo_carga_s": segundos(problema.t_carga_ms),
            "tiempo_corte_s": segundos(problema.t_corte_ms),
            "tiempo_ajuste_s": segundos(problema.t_ajuste_ms),
            "tarifa_maquina_mxn_h": mxn(problema.tarifa_maquina_centavos_h),
        },
        "configuracion": {
            "poblacion": resultado.config.poblacion,
            "generaciones": resultado.config.generaciones,
            "probabilidad_cruce": resultado.config.p_cruce,
            "probabilidad_mutacion_por_gen": resultado.p_mutacion_usada,
            "semilla": resultado.config.semilla,
            "seleccion": resultado.config.seleccion,
            "referencias_aptitud_C_F_T": list(triple_legible(resultado.referencias)),
        },
        "ejecucion": {
            "evaluaciones": resultado.evaluaciones,
            "genes_mutados": resultado.genes_mutados,
            "tiempo_de_computo_s": round(resultado.tiempo_computo_s, 4),
            "motivo_de_parada": resultado.motivo_parada,
        },
        "tres_individuos": [{
            "id_individuo": e["individuo"].id,
            "aptitud": e["individuo"].aptitud,
            "rango": e["individuo"].rango,
            "plan_repetido": e["repetido"],
            "claves": e["individuo"].claves,
            "comprobaciones": verificar_plan(problema, e["individuo"].plan),
            **plan_a_dict(problema, e["individuo"].plan),
        } for e in tres],
        "no_dominados_encontrados_C_F_T": [list(triple_legible(t)) for t in resultado.frente_archivo],
        "evolucion": [{
            "generacion": h["generacion"],
            "A_max": round(h["A_max"], 6), "A_prom": round(h["A_prom"], 6),
            "C_min_mxn": mxn(h["C_min"]), "C_prom_mxn": round(mxn(h["C_prom"]), 2),
            "F_min": h["F_min"], "F_prom": round(h["F_prom"], 3),
            "T_min_s": segundos(h["T_min"]), "T_prom_s": round(segundos(h["T_prom"]), 2),
        } for h in resultado.historial],
        "comparacion": comparacion,
    }


def _csv(filas: list[dict]) -> str:
    if not filas:
        return ""
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, fieldnames=list(filas[0].keys()))
    escritor.writeheader()
    escritor.writerows(filas)
    return salida.getvalue()


def csv_hoja_de_corte(tres: list[dict]) -> str:
    filas = []
    for numero, elegido in enumerate(tres, start=1):
        for fila in hoja_de_corte(elegido["individuo"].plan):
            filas.append({"Individuo": numero, **fila})
    return _csv(filas)


def csv_plan(plan: Plan) -> str:
    """Hoja de corte de un solo plan. Empieza con la marca BOM para que Excel lea bien los acentos."""
    return "\ufeff" + _csv(hoja_de_corte(plan))


def csv_resultados(problema: Problema, tres: list[dict]) -> str:
    filas = []
    for n, e in enumerate(tres, start=1):
        ind = e["individuo"]
        inf = informe_economico(problema, ind.plan)
        filas.append({
            **fila_resumen(f"Individuo {n}", ind.plan, ind.aptitud, ind.rango, e["repetido"]),
            "Ingreso (MXN)": mxn(inf["ingreso"]),
            "Maquinaria (MXN)": mxn(inf["maquinaria"]),
            "Utilidad (MXN)": mxn(inf["utilidad"]),
        })
    return _csv(filas)
