import json
import random
import subprocess
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.entrada_json import (
    cargar_escenario,
    claves_desde_dict,
    escenario_desde_dict,
    leer_documento,
)
from cortegen.planificacion.evaluacion import calcular_referencias, evaluar, puntuar
from cortegen.planificacion.reglas import configuraciones_factibles, validar_escenario

ROOT = Path(__file__).resolve().parents[2]
DATOS = ROOT / "datos" / "planificacion"


@pytest.mark.parametrize(
    "nombre,costo,tiempo,f,j",
    [
        ("ejemplo_estudio.json", 14000, 177001, 2, "0.245362464024"),
        ("ejemplo_guia_v3.json", 35000, 257266, 2, "0.228010721924"),
    ],
)
def test_ejemplos_publicados_son_ejecutables(nombre, costo, tiempo, f, j):
    documento = leer_documento(DATOS / nombre)
    escenario = escenario_desde_dict(documento)
    resultado = evaluar(
        escenario, decodificar(escenario, claves_desde_dict(documento, len(escenario.piezas)))
    )
    assert resultado.objetivos == (costo, tiempo, f)
    assert str(puntuar(resultado, calcular_referencias(escenario))) == j


def test_catalogo_aprobado_conserva_variedad_y_matriz_como_datos():
    escenario = cargar_escenario(DATOS / "catalogo_base.json")
    assert tuple(
        map(
            len,
            (
                escenario.perfiles,
                escenario.configuraciones,
                escenario.inventario,
                escenario.ofertas,
            ),
        )
    ) == (16, 11, 32, 48)
    pieza = replace(escenario.piezas[0], perfil_id="P01", longitud_cmm=100000)
    assert {c.maquina_id for c in configuraciones_factibles(escenario, pieza, "P01", 400000)} == {
        "M03",
        "M04",
        "M05",
    }
    sin_vblock = replace(escenario, accesorios=frozenset({"apoyo_largo"}))
    validar_escenario(sin_vblock)  # el lote original no tiene redondos
    redonda = replace(pieza, perfil_id="P13")
    assert not configuraciones_factibles(sin_vblock, redonda, "P13", 400000)
    rng = random.Random(42)
    # Un lote que sí recorre todos los perfiles del catálogo.
    escenario = replace(
        escenario,
        piezas=tuple(
            replace(pieza, id=f"p{i}", perfil_id=p.id) for i, p in enumerate(escenario.perfiles)
        ),
    )
    for _ in range(60):
        claves = tuple(tuple(rng.random() for _ in range(4)) for _ in escenario.piezas)
        assert evaluar(escenario, decodificar(escenario, claves)).fragmentacion >= 0


@pytest.mark.parametrize(
    "cambio",
    [
        lambda d: d.update(schema_version="3.0"),
        lambda d: d["ofertas"][0].update(stock=3),
        lambda d: d["inventario"][0].update(tipo="remanente"),
        lambda d: d["piezas"][0].update(longitud_mm="1.001"),
        lambda d: d["piezas"][0].update(longitud_mm=True),
        lambda d: d["perfiles"][0].update(altura_mm="NaN"),
        lambda d: d["maquinas"][0].update(disco_inicial_id="NO"),
        lambda d: d["configuraciones"][0].update(perfiles_compatibles=["P", "P"]),
        lambda d: d["piezas"][0].pop("pedido_id"),
        lambda d: d.update(parametros={"desconocido": 1}),
    ],
)
def test_entrada_rechaza_campos_que_cambian_el_contrato(cambio):
    datos = deepcopy(leer_documento(DATOS / "ejemplo_estudio.json"))
    cambio(datos)
    with pytest.raises(ValueError):
        escenario_desde_dict(datos)


def test_json_no_finito_y_booleanos_en_claves_no_se_normalizan(tmp_path):
    ruta = tmp_path / "mal.json"
    ruta.write_text('{"v":NaN}')
    with pytest.raises(ValueError, match="no finito"):
        leer_documento(ruta)
    documento = leer_documento(DATOS / "ejemplo_estudio.json")
    documento["claves"][0][0] = False
    with pytest.raises(ValueError):
        claves_desde_dict(documento, 4)


def test_comando_publico_no_arranca_el_ag_y_muestra_traza():
    proceso = subprocess.run(
        [sys.executable, "-m", "cortegen.planificacion", str(DATOS / "ejemplo_estudio.json")],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    salida = json.loads(proceso.stdout)
    assert salida["ag_ejecutado"] is False
    assert salida["evaluacion"] == {
        "costo_centavos": 14000,
        "tiempo_ms": 177001,
        "fragmentacion": 2,
    }
    assert salida["J_recomendacion"] == "0.245362464024"
    assert len(salida["plan"]["atenciones"]) == 4
    invalido = subprocess.run(
        [sys.executable, "-m", "cortegen.planificacion", "no_existe.json"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    assert invalido.returncode == 2 and "Traceback" not in invalido.stderr
