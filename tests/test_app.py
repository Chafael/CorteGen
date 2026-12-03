"""La interfaz arranca y ejecuta sin errores (se omite si falta streamlit)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _presionar(app, etiqueta):
    next(b for b in app.button if b.label == etiqueta).click()
    return app.run()


def _seccion(app, nombre):
    """Elige una sección de la pestaña «Cómo funciona»."""
    app.segmented_control[0].set_value(nombre)
    return app.run()


def _sin_errores(app):
    assert not app.exception, [e.value for e in app.exception]
    assert not app.error, [e.value for e in app.error]


def test_ejecucion_con_el_escenario_inicial():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _sin_errores(app)
    _presionar(app, "Calcular el mejor plan")
    _sin_errores(app)
    metricas = {m.label: m.value for m in app.metric}
    assert metricas["Piezas del pedido"] == "20"
    assert metricas["Clientes"] == "2"
    assert metricas["Evaluaciones"] == "10050"


@pytest.mark.parametrize("indice", [1, 2, 3, 4])
def test_cada_escenario_se_carga_y_ejecuta(indice):
    app = AppTest.from_file(APP, default_timeout=180).run()
    nombre = app.selectbox[0].options[indice]
    app.selectbox[0].set_value(nombre).run()
    _presionar(app, "Cargar escenario")
    _presionar(app, "Calcular el mejor plan")
    _sin_errores(app)


def test_pedido_aleatorio_y_seleccion_por_aptitud():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _presionar(app, "Generar pedido")
    next(r for r in app.radio if r.key == "modo_seleccion").set_value("aptitud").run()
    _presionar(app, "Calcular el mejor plan")
    _sin_errores(app)


def test_demostraciones_y_casos_limite():
    app = AppTest.from_file(APP, default_timeout=240).run()
    _presionar(app, "Calcular el mejor plan")
    _seccion(app, "Paso a paso")
    _presionar(app, "Repetir con otro sorteo")
    _seccion(app, "Casos límite")
    _presionar(app, "Ejecutar los casos límite")
    _sin_errores(app)
    metricas = {m.label: m.value for m in app.metric}
    total = metricas["Casos correctos"].split(" de ")
    assert total[0] == total[1]


def test_pestana_de_rendimiento():
    app = AppTest.from_file(APP, default_timeout=300).run()
    _seccion(app, "Rendimiento")
    _presionar(app, "Ejecutar los casos de rendimiento")
    _sin_errores(app)
    metricas = {m.label: m.value for m in app.metric}
    assert metricas["Casos cumplidos"] == "10 de 10"


def test_todas_las_secciones_y_modos_del_taller():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _presionar(app, "Calcular el mejor plan")
    for nombre in ("Modelo", "Paso a paso", "Evolución", "Comparación", "Casos límite", "Rendimiento"):
        _seccion(app, nombre)
        _sin_errores(app)
    radio = next(r for r in app.radio if r.key == "modo_taller")
    for modo in radio.options:
        radio.set_value(modo).run()
        _sin_errores(app)
        radio = next(r for r in app.radio if r.key == "modo_taller")
    # Las descargas ahora están al final de Resultados.
    assert "Descargar resultados" in [s.value for s in app.subheader]
