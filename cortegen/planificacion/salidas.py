"""Tablas y exportaciones del modelo nuevo. Ningún cálculo vive en la interfaz."""

import csv
import io
import json
from collections import defaultdict
from dataclasses import asdict
from decimal import ROUND_HALF_UP, Decimal

from cortegen import __version__

from .compatibilidad import ficha_perfil, regla_material_aplicable
from .dominio import BarraInventario, Escenario, Plan
from .recomendacion import seleccionar_alternativas
from .unidades import entero


def hoja_corte(escenario: Escenario, plan: Plan) -> list[dict]:
    piezas = {p.id: p for p in escenario.piezas}
    fuentes = {b.id: b for b in plan.barras}
    configs = {c.id: c for c in escenario.configuraciones}
    perfiles = {p.id: p for p in escenario.perfiles}
    materiales = {m.id: m for m in escenario.materiales}
    fuentes_catalogo = {f.id: f for f in escenario.inventario + escenario.ofertas}
    maquinas = {m.id: m for m in escenario.maquinas}
    discos = {d.id: d for d in escenario.discos}
    filas = []
    for paso, a in enumerate(plan.atenciones, 1):
        p = piezas[a.pieza_id]
        c = configs.get(a.configuracion_id)
        fuente = fuentes_catalogo[fuentes[a.barra_id].fuente_id]
        material = materiales[fuente.material_id]
        regla = (
            regla_material_aplicable(escenario, p.material_id, fuente.material_id, p.pedido_id)
            if p.material_id != fuente.material_id
            else None
        )
        filas.append(
            dict(
                paso=paso,
                pedido=p.pedido_id,
                cliente=p.cliente_id,
                pieza=p.id,
                barra=a.barra_id,
                fuente=fuentes[a.barra_id].fuente_id,
                perfil=p.perfil_id,
                descripcion_perfil=ficha_perfil(perfiles[p.perfil_id]),
                material_requerido=p.material_id,
                material_utilizado=fuente.material_id,
                sustitucion=p.material_id != fuente.material_id,
                tipo_autorizacion=regla.tipo if regla else "",
                autorizacion=regla.autorizacion if regla else "",
                fundamento_sustitucion=regla.fundamento if regla else "",
                fuentes_sustitucion=", ".join(sorted(regla.fuentes)) if regla else "",
                aleacion=material.aleacion,
                temple=material.temple,
                longitud_mm=p.longitud_cmm / 100,
                configuracion=c.id if c else "Sin corte",
                maquina=c.maquina_id if c else "",
                disco=c.disco_id if c else "",
                modelo_maquina=maquinas[c.maquina_id].modelo if c else "",
                sku_disco=discos[c.disco_id].sku if c and c.disco_id in discos else "",
                rpm=c.rpm if c else 0,
                kerf_mm=c.kerf_cmm / 100 if c else 0,
                tramo_antes_mm=a.restante_antes_cmm / 100,
                remanente_mm=a.restante_despues_cmm / 100,
            )
        )
    return filas


def tabla_barras(escenario: Escenario, plan: Plan) -> list[dict]:
    fuentes = {f.id: f for f in escenario.inventario + escenario.ofertas}
    return [
        dict(
            barra=b.id,
            fuente=b.fuente_id,
            origen="Inventario" if isinstance(fuentes[b.fuente_id], BarraInventario) else "Compra",
            perfil=fuentes[b.fuente_id].perfil_id,
            material=fuentes[b.fuente_id].material_id,
            aleacion=next(
                m.aleacion for m in escenario.materiales if m.id == fuentes[b.fuente_id].material_id
            ),
            temple=next(
                m.temple for m in escenario.materiales if m.id == fuentes[b.fuente_id].material_id
            ),
            longitud_mm=b.longitud_inicial_cmm / 100,
            remanente_mm=b.restante_cmm / 100,
            compra_mxn=getattr(fuentes[b.fuente_id], "precio_centavos", 0) / 100,
        )
        for b in plan.barras
    ]


def tabla_eventos(escenario: Escenario, plan: Plan) -> list[dict]:
    piezas = {p.id: p for p in escenario.piezas}
    reloj = 0
    filas = []
    for paso, e in enumerate(plan.eventos, 1):
        filas.append(
            dict(
                paso=paso,
                pedido=piezas[e.pieza_id].pedido_id,
                pieza=e.pieza_id,
                barra=e.barra_id,
                estacion=e.maquina_id or "Entrega",
                estacion_origen=e.estacion_origen_id or "",
                evento=e.tipo.value,
                disco_antes=e.disco_antes or "",
                disco_despues=e.disco_despues or "",
                medida_antes_mm=e.medida_antes_cmm / 100
                if e.medida_antes_cmm is not None
                else None,
                medida_despues_mm=e.medida_despues_cmm / 100
                if e.medida_despues_cmm is not None
                else None,
                barra_antes=e.barra_antes,
                barra_despues=e.barra_despues,
                inicio_s=reloj / 1000,
                duracion_s=e.duracion_ms / 1000,
                fin_s=(reloj + e.duracion_ms) / 1000,
            )
        )
        reloj += e.duracion_ms
    return filas


def repartir_centavos(total: int, pesos: dict[str, int]) -> dict[str, int]:
    entero(total, "importe")
    for peso in pesos.values():
        entero(peso, "peso de reparto")
    suma = sum(pesos.values())
    if suma == 0:
        if total:
            raise ValueError("No se puede repartir un importe positivo sin pesos.")
        return {k: 0 for k in pesos}
    cuotas = {k: total * v // suma for k, v in pesos.items()}
    orden = sorted(pesos, key=lambda k: (-(total * pesos[k] % suma), k))
    for k in orden[: total - sum(cuotas.values())]:
        cuotas[k] += 1
    return cuotas


def cotizacion(escenario: Escenario, plan: Plan, tarifa_centavos_h=30000) -> dict:
    entero(tarifa_centavos_h, "tarifa")
    piezas = {p.id: p for p in escenario.piezas}
    pedidos = sorted({p.pedido_id for p in escenario.piezas})
    compra = {o: 0 for o in pedidos}
    tiempos = {o: 0 for o in pedidos}
    ofertas = {f.id: f for f in escenario.ofertas}
    for barra in plan.barras:
        if barra.fuente_id not in ofertas:
            continue
        pesos = defaultdict(int)
        for a in plan.atenciones:
            if a.barra_id == barra.id:
                p = piezas[a.pieza_id]
                pesos[p.pedido_id] += p.longitud_cmm
        for o, v in repartir_centavos(
            ofertas[barra.fuente_id].precio_centavos, dict(pesos)
        ).items():
            compra[o] += v
    for e in plan.eventos:
        tiempos[piezas[e.pieza_id].pedido_id] += e.duracion_ms
    cargo = int(
        (Decimal(sum(tiempos.values())) * tarifa_centavos_h / 3600000).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )
    cargos = repartir_centavos(cargo, tiempos)
    filas = []
    for o in pedidos:
        ingreso = sum(p.precio_venta_centavos for p in escenario.piezas if p.pedido_id == o)
        filas.append(
            dict(
                pedido=o,
                cliente=next(p.cliente_id for p in escenario.piezas if p.pedido_id == o),
                ingreso_centavos=ingreso,
                compra_centavos=compra[o],
                operacion_centavos=cargos[o],
                resultado_centavos=ingreso - compra[o] - cargos[o],
                tiempo_ms=tiempos[o],
            )
        )
    return dict(
        pedidos=filas,
        ingreso_centavos=sum(f["ingreso_centavos"] for f in filas),
        compra_centavos=sum(compra.values()),
        operacion_centavos=cargo,
        resultado_centavos=sum(f["resultado_centavos"] for f in filas),
    )


def _entrada(valor):
    if isinstance(valor, dict):
        return {
            k[:-4] + "_mm" if k.endswith("_cmm") else k: str(Decimal(v) / 100)
            if k.endswith("_cmm")
            else _entrada(v)
            for k, v in valor.items()
        }
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, (tuple, list)):
        return [_entrada(v) for v in valor]
    if isinstance(valor, frozenset):
        return sorted(valor)
    return valor


def escenario_a_dict(escenario: Escenario) -> dict:
    return {"schema_version": "1.1" if escenario.discos else "1.0", **_entrada(asdict(escenario))}


def exportar_json(resultado, pesos) -> bytes:
    alternativas = seleccionar_alternativas(resultado, pesos)
    datos = dict(
        schema_version="ejecucion-1.0",
        version_implementacion=__version__,
        metodo="NSGA-II; recomendación posterior con J",
        escenario=escenario_a_dict(resultado.escenario),
        config=asdict(resultado.config),
        referencias=asdict(resultado.referencias),
        pesos_recomendacion=[str(p) for p in pesos],
        evaluaciones=resultado.evaluaciones,
        generaciones_completadas=len(resultado.historial) - 1,
        tiempo_computo_s=resultado.tiempo_computo_s,
        motivo_parada=resultado.motivo_parada,
        historial=resultado.historial,
        pesos_historial=[str(p) for p in resultado.pesos_historial],
        recomendados=[
            dict(
                id=a.individuo.id,
                etiqueta=a.etiqueta,
                J=str(a.j),
                equivalente=a.objetivos_equivalentes,
            )
            for a in alternativas
        ],
        archivo=[asdict(i) for i in resultado.archivo],
    )
    return json.dumps(datos, ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")


def csv_filas(filas: list[dict]) -> bytes:
    salida = io.StringIO(newline="")
    if filas:
        writer = csv.DictWriter(salida, fieldnames=list(filas[0]))
        writer.writeheader()
        writer.writerows({k: _celda(v) for k, v in fila.items()} for fila in filas)
    return salida.getvalue().encode("utf-8-sig")


def _celda(valor):
    if isinstance(valor, str) and valor.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def exportar_excel(resultado, pesos, tarifa_centavos_h=30000) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    libro = Workbook()
    libro.remove(libro.active)

    def hoja(nombre, filas):
        ws = libro.create_sheet(nombre)
        if not filas:
            return
        ws.append(list(filas[0]))
        for fila in filas:
            ws.append([_celda(v) for v in fila.values()])
        for cell in ws[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="14304B")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(
                45, max(14, max(len(str(c.value or "")) for c in col) + 2)
            )

    alternativas = seleccionar_alternativas(resultado, pesos)
    hoja(
        "Alternativas",
        [
            dict(
                etiqueta=a.etiqueta, id=a.individuo.id, **asdict(a.individuo.evaluacion), J=str(a.j)
            )
            for a in alternativas
        ],
    )
    for n, a in enumerate(alternativas, 1):
        hoja(f"{n} Cortes", hoja_corte(resultado.escenario, a.individuo.plan))
        hoja(f"{n} Barras", tabla_barras(resultado.escenario, a.individuo.plan))
        hoja(f"{n} Eventos", tabla_eventos(resultado.escenario, a.individuo.plan))
        hoja(
            f"{n} Cotizacion",
            cotizacion(resultado.escenario, a.individuo.plan, tarifa_centavos_h)["pedidos"],
        )
    hoja("Evolucion", list(resultado.historial))
    hoja(
        "Materiales",
        [
            dict(
                id=m.id, aleacion=m.aleacion, temple=m.temple, fuentes=", ".join(sorted(m.fuentes))
            )
            for m in resultado.escenario.materiales
        ],
    )
    hoja("Fuentes documentales", [asdict(f) for f in resultado.escenario.procedencia.fuentes])
    hoja(
        "Procedencia",
        [
            dict(campo=k, valor=str(v))
            for k, v in asdict(resultado.escenario.procedencia).items()
            if k != "fuentes"
        ],
    )
    hoja(
        "Reproduccion",
        [dict(parametro=k, valor=str(v)) for k, v in asdict(resultado.config).items()]
        + [dict(parametro="orden_objetivos", valor="C,T,F")]
        + [dict(parametro=f"peso_{k}", valor=str(v)) for k, v in zip(("C", "T", "F"), pesos)],
    )
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
