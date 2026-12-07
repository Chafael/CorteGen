"""Regresión de la interfaz anterior conservada durante la migración. La interfaz recorre el flujo del taller sin errores (se omite si falta streamlit)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app_anterior.py")


def _presionar(app, etiqueta):
    next(b for b in app.button if b.label == etiqueta).click()
    return app.run()


def _ir_a(app, vista):
    app.segmented_control(key="vista").set_value(vista)
    return app.run()


def _sin_errores(app):
    assert not app.exception, [e.value for e in app.exception]
    assert not app.error, [e.value for e in app.error]


def _metricas(app):
    return {m.label: m.value for m in app.metric}


def test_cotizar_aceptar_y_revisar_un_pedido():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _sin_errores(app)
    inventario_antes = int(app.session_state["almacen"]["inventario"]["cantidad"].sum())
    _presionar(app, "Cotizar")
    _sin_errores(app)
    assert app.session_state["cotizacion"] is not None
    _presionar(app, "Realizar pedido")
    _sin_errores(app)
    assert app.session_state["vista"] == "Pedidos"
    pedido = app.session_state["pedidos"][0]
    assert pedido["cliente"] == "Herrería San José" and pedido["problema"].n == 10
    metricas = _metricas(app)
    assert metricas["Evaluaciones"] == "10050"
    assert {"Precio al cliente", "Tu ganancia", "Barras", "Sobrantes para el cliente", "Tiempo de corte"} <= set(metricas)
    # Los retazos que usa el pedido se descuentan del almacén.
    inventario_despues = int(app.session_state["almacen"]["inventario"]["cantidad"].sum())
    assert inventario_antes - inventario_despues == pedido["plan"].retazos_usados


def test_agregar_piezas_a_un_pedido_aceptado():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _presionar(app, "Cotizar")
    _presionar(app, "Realizar pedido")
    _presionar(app, "Agregar al pedido")
    _sin_errores(app)
    extras = app.session_state["pedidos"][0]["extras"]
    assert len(extras) == 1 and extras[0]["cargo_centavos"] > 0


def test_pedido_al_azar():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _presionar(app, "Llenar al azar")
    _presionar(app, "Cotizar")
    _sin_errores(app)
    assert app.session_state["cotizacion"] is not None


def test_cliente_vacio_avisa():
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.text_input[0].set_value("").run()
    _presionar(app, "Cotizar")
    assert any("nombre del cliente" in e.value for e in app.error)


def test_secciones_informativas():
    app = AppTest.from_file(APP, default_timeout=60).run()
    for vista in ("Pedidos", "Almacén", "Configuración", "Acerca del proyecto"):
        _ir_a(app, vista)
        _sin_errores(app)
    subtitulos = [s.value for s in app.subheader]
    for esperado in ("Variables de decisión", "Qué se optimiza", "Base de conocimiento y estructuras de datos"):
        assert esperado in subtitulos


def test_casos_de_rendimiento():
    app = AppTest.from_file(APP, default_timeout=300).run()
    _ir_a(app, "Acerca del proyecto")
    _presionar(app, "Ejecutar los casos de rendimiento")
    _sin_errores(app)
    assert _metricas(app)["Casos cumplidos"] == "10 de 10"
