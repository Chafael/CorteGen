"""Protocolo reproducible del modelo p/a/s/h: python -m experimentos.protocolo_rectificado.

--piloto reduce P/G, conserva las 30 semillas y las seis familias. --sensibilidad
agrega corridas independientes para tiempos, umbral y pesos. Nunca utiliza el
constructor histórico ni atribuye optimalidad a una enumeración truncada.
"""

import argparse
import csv
import hashlib
import json
import statistics
import time
from dataclasses import asdict, replace
from decimal import Decimal
from pathlib import Path

from cortegen import __version__
from cortegen.planificacion.comparacion import (
    busqueda_aleatoria,
    enumerar_exacto,
    heuristica_determinista,
)
from cortegen.planificacion.dominio import BarraInventario, OfertaCompra
from cortegen.planificacion.entrada_json import cargar_escenario
from cortegen.planificacion.evaluacion import calcular_referencias, puntuar
from cortegen.planificacion.evolucion import PESOS_BASE, ConfigAG, ejecutar_ag
from cortegen.planificacion.reglas import validar_escenario
from cortegen.planificacion.salidas import escenario_a_dict

RAIZ = Path(__file__).resolve().parents[1]


def escenarios_del_protocolo():
    base = cargar_escenario(RAIZ / "datos/planificacion/catalogo_base.json")

    # Un mismo catálogo y modelo de estados; subconjuntos independientes y explícitos.
    def preparar(nombre, perfiles, longitudes):
        usados = set(perfiles)
        piezas = tuple(
            replace(
                base.piezas[i % len(base.piezas)],
                id=f"{nombre}-P{i + 1}",
                perfil_id=perfiles[i % len(perfiles)],
                longitud_cmm=int(Decimal(str(longitud)) * 100),
            )
            for i, longitud in enumerate(longitudes)
        )
        configs = tuple(
            replace(c, perfiles_compatibles=c.perfiles_compatibles & usados)
            for c in base.configuraciones
            if c.perfiles_compatibles & usados
        )
        e = replace(
            base,
            piezas=piezas,
            perfiles=tuple(p for p in base.perfiles if p.id in usados),
            configuraciones=configs,
            inventario=tuple(f for f in base.inventario if f.perfil_id in usados),
            ofertas=tuple(f for f in base.ofertas if f.perfil_id in usados),
            descripcion=nombre,
        )
        return e

    unico = preparar("perfil_unico", ["P06"], [700, 1100, 1500, 1900])
    combinado = preparar("pedidos_combinados", ["P06"], [1200, 1800, 1000, 1500])
    mixto = preparar("perfiles_con_cambio", ["P06", "P13"], [1200, 1000, 1300, 1100])
    maquinas = {"M01", "M03"}
    mixto = replace(
        mixto,
        configuraciones=tuple(
            replace(c, perfiles_compatibles=frozenset({"P06" if c.id == "C01" else "P13"}))
            for c in mixto.configuraciones
            if c.id in {"C01", "C03"}
        ),
        maquinas=tuple(m for m in mixto.maquinas if m.id in maquinas),
        discos=tuple(d for d in mixto.discos if d.id in {"H01", "H03"}),
    )
    kerf = preparar("borde_kerf", ["P06"], [1000, 996.6])
    kerf = replace(
        kerf,
        inventario=(BarraInventario("I-BORDE", "P06", 200000),),
        ofertas=(
            OfertaCompra("V-BORDE", "P06", 200000, 18000),
            OfertaCompra("V-LARGA", "P06", 400000, 32000),
        ),
    )
    escaso = replace(
        combinado, descripcion="inventario_escaso", inventario=combinado.inventario[:1]
    )
    medidas = preparar("secuencia_medidas", ["P06"], [1000, 1300, 1000, 1300])
    escenarios = [unico, combinado, mixto, kerf, escaso, medidas]
    for e in escenarios:
        validar_escenario(e)
    return escenarios


def variantes(escenario, sensibilidad=False):
    yield "base", escenario, PESOS_BASE
    if not sensibilidad:
        return
    for factor in (Decimal("0.5"), Decimal("2")):
        for familia, campos in [
            ("manipulacion", ("carga_ms", "recarga_ms", "ajuste_ms", "sujecion_ms")),
            ("cambios", ("traslado_ms", "cambio_disco_ms")),
        ]:
            cambios = {c: int(getattr(escenario.parametros, c) * factor) for c in campos}
            yield (
                f"{familia}_x{factor}",
                replace(escenario, parametros=replace(escenario.parametros, **cambios)),
                PESOS_BASE,
            )
    for factor in (Decimal("0.5"), Decimal("2")):
        corte = replace(
            escenario,
            parametros=replace(
                escenario.parametros,
                aproximacion_ms=int(escenario.parametros.aproximacion_ms * factor),
            ),
            configuraciones=tuple(
                replace(c, avance_mm_min=c.avance_mm_min / factor)
                for c in escenario.configuraciones
            ),
        )
        yield f"corte_x{factor}", corte, PESOS_BASE
    for umbral in (150, 600):
        yield (
            f"umbral_{umbral}",
            replace(
                escenario,
                parametros=replace(escenario.parametros, umbral_remanente_cmm=umbral * 100),
            ),
            PESOS_BASE,
        )
    for etiqueta, pesos in [
        ("prioridad_costo", ("0.7", "0.2", "0.1")),
        ("prioridad_tiempo", ("0.2", "0.6", "0.2")),
    ]:
        yield etiqueta, escenario, tuple(Decimal(p) for p in pesos)


def _fila(nombre, variante, metodo, semilla, resultado, referencias, pesos, duracion):
    mejor = min(resultado.archivo, key=lambda i: (puntuar(i.evaluacion, referencias, pesos), i.id))
    return dict(
        escenario=nombre,
        variante=variante,
        metodo=metodo,
        semilla=semilla,
        evaluaciones=resultado.evaluaciones,
        C_centavos=mejor.evaluacion.costo_centavos,
        T_ms=mejor.evaluacion.tiempo_ms,
        F=mejor.evaluacion.fragmentacion,
        J=str(puntuar(mejor.evaluacion, referencias, pesos)),
        planes_archivados=len(resultado.archivo),
        vectores_archivados=len({i.objetivos for i in resultado.archivo}),
        computo_s=duracion,
    )


def ejecutar_protocolo(config=ConfigAG(), semillas=range(42, 72), sensibilidad=False):
    huella = {
        str(p.relative_to(RAIZ)): hashlib.sha256(p.read_bytes()).hexdigest()
        for carpeta in ("cortegen/planificacion", "experimentos")
        for p in sorted((RAIZ / carpeta).glob("*.py"))
    }
    filas = []
    escenarios = escenarios_del_protocolo()
    entradas = []
    for original in escenarios:
        for etiqueta, e, pesos in variantes(original, sensibilidad):
            referencias = calcular_referencias(e)
            entradas.append(
                dict(
                    nombre=original.descripcion,
                    variante=etiqueta,
                    pesos=[str(p) for p in pesos],
                    referencias=asdict(referencias),
                    escenario=escenario_a_dict(e),
                )
            )
            inicio = time.perf_counter()
            heuristica = heuristica_determinista(e)
            filas.append(
                _fila(
                    original.descripcion,
                    etiqueta,
                    "Heurística",
                    None,
                    heuristica,
                    referencias,
                    pesos,
                    time.perf_counter() - inicio,
                )
            )
            for seed in semillas:
                inicio = time.perf_counter()
                ag = ejecutar_ag(e, replace(config, semilla=seed), pesos_historial=pesos)
                filas.append(
                    _fila(
                        original.descripcion,
                        etiqueta,
                        "NSGA-II",
                        seed,
                        ag,
                        referencias,
                        pesos,
                        time.perf_counter() - inicio,
                    )
                )
                inicio = time.perf_counter()
                azar = busqueda_aleatoria(e, ag.evaluaciones, seed)
                filas.append(
                    _fila(
                        original.descripcion,
                        etiqueta,
                        "Aleatoria",
                        seed,
                        azar,
                        referencias,
                        pesos,
                        time.perf_counter() - inicio,
                    )
                )
            print(
                f"{original.descripcion} / {etiqueta}: {len(semillas)} semillas completadas",
                flush=True,
            )
    grupos = {}
    for f in filas:
        grupos.setdefault((f["escenario"], f["variante"], f["metodo"]), []).append(f)
    resumen = []
    for (nombre, variante, metodo), grupo in grupos.items():
        valores = [float(f["J"]) for f in grupo]
        resumen.append(
            dict(
                escenario=nombre,
                variante=variante,
                metodo=metodo,
                repeticiones=len(grupo),
                J_media=statistics.mean(valores),
                J_mediana=statistics.median(valores),
                J_desviacion=statistics.pstdev(valores),
                J_min=min(valores),
                J_max=max(valores),
                computo_mediano_s=statistics.median(f["computo_s"] for f in grupo),
            )
        )
    # Una instancia mínima del mismo modelo para un certificado exacto alcanzable.
    pequeno = replace(
        escenarios[3],
        piezas=escenarios[3].piezas[:2],
        configuraciones=tuple(c for c in escenarios[3].configuraciones if c.id in {"C01", "C09"}),
        maquinas=tuple(m for m in escenarios[3].maquinas if m.id in {"M01", "M05"}),
    )
    exacto = enumerar_exacto(pequeno, max_piezas=2, max_nodos=100000)
    certificado = dict(
        escenario=escenario_a_dict(pequeno),
        nodos=exacto.nodos,
        evaluaciones=exacto.evaluaciones,
        exhaustivo=exacto.exhaustivo,
        frente=sorted({i.objetivos for i in exacto.archivo}),
    )
    return filas, dict(
        version_implementacion=__version__,
        huella_archivos_implementacion=huella,
        config=asdict(config),
        semillas=list(semillas),
        sensibilidad=sensibilidad,
        resumen=resumen,
        entradas=entradas,
        exacto=certificado,
        limites=[
            "La heurística evalúa un plan: no equivale al presupuesto evolutivo.",
            "J compara recomendaciones; no mide por sí solo la cobertura del frente.",
            "No se compara contra el AG escalar histórico: su constructor es distinto.",
            "Solo la instancia marcada exhaustiva tiene un frente exacto certificado.",
        ],
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--piloto", action="store_true", help="P=12/G=8; mantiene 30 semillas y seis familias"
    )
    parser.add_argument("--sensibilidad", action="store_true")
    parser.add_argument("--salida", type=Path, default=RAIZ / "resultados/rectificado")
    args = parser.parse_args(argv)
    config = ConfigAG(12, 8) if args.piloto else ConfigAG()
    filas, resumen = ejecutar_protocolo(config, sensibilidad=args.sensibilidad)
    args.salida.mkdir(parents=True, exist_ok=True)
    with (args.salida / "ejecuciones.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(filas[0]))
        writer.writeheader()
        writer.writerows(filas)
    (args.salida / "resumen.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
