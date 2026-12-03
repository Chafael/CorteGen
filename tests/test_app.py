"""La interfaz arranca y ejecuta sin errores (se omite si falta streamlit)."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _presionar(app, etiqueta):
    next(b for b in app.button if b.label == etiqueta).click()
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


def test_pedido_aleatorio():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _presionar(app, "Generar pedido")
    _presionar(app, "Calcular el mejor plan")
    _sin_errores(app)


def test_casos_de_rendimiento():
    app = AppTest.from_file(APP, default_timeout=300).run()
    _presionar(app, "Ejecutar los casos de rendimiento")
    _sin_errores(app)
    metricas = {m.label: m.value for m in app.metric}
    assert metricas["Casos cumplidos"] == "10 de 10"


def test_resultados_y_modos_del_taller():
    app = AppTest.from_file(APP, default_timeout=180).run()
    _presionar(app, "Calcular el mejor plan")
    subtitulos = [s.value for s in app.subheader]
    for esperado in ("Cómo fue mejorando", "Las tres opciones que encontró", "Descargar resultados",
                     "Variables de decisión", "Qué se optimiza", "Estructuras de datos"):
        assert esperado in subtitulos, esperado
    radio = next(r for r in app.radio if r.key == "modo_taller")
    for modo in radio.options:
        radio.set_value(modo).run()
        _sin_errores(app)
        radio = next(r for r in app.radio if r.key == "modo_taller")
