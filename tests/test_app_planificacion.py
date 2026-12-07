"""Flujo completo de la app actual con el AG y el constructor rectificado."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def iniciar():
    app = AppTest.from_file(APP, default_timeout=120).run()
    app.number_input(key="poblacion").set_value(12)
    app.number_input(key="generaciones").set_value(3)
    return app


def sin_errores(app):
    assert not app.exception, [x.value for x in app.exception]
    assert not app.error, [x.value for x in app.error]


def test_capturar_lote_optimizar_y_revisar_alternativas():
    app = iniciar()
    app.button(key="optimizar").click().run()
    sin_errores(app)
    r = app.session_state["ejecucion"]
    assert r.evaluaciones == 48 and len({p.pedido_id for p in r.escenario.piezas}) == 2
    assert {"Compra adicional", "Tiempo operativo", "Fragmentación", "Puntuación J"} <= {
        m.label for m in app.metric
    }
    app.selectbox(key="plan_seleccionado").select("Alternativa 1").run()
    sin_errores(app)
    app.checkbox(key="vista_3d").check().run()
    sin_errores(app)
    assert app.session_state["ejecucion"] == r


def test_generar_varios_pedidos_y_optimizarlos_juntos():
    app = iniciar()
    app.number_input(key="numero_pedidos").set_value(3)
    app.button(key="generar_pedidos").click().run()
    assert len({f["pedido"] for f in app.session_state["lineas"]}) == 3
    app.button(key="optimizar").click().run()
    sin_errores(app)
    assert len({p.pedido_id for p in app.session_state["ejecucion"].escenario.piezas}) == 3


def test_cambiar_pesos_recomienda_sin_ejecutar_el_ag():
    app = iniciar()
    app.button(key="optimizar").click().run()
    r = app.session_state["ejecucion"]
    app.number_input(key="peso_C").set_value(10)
    app.number_input(key="peso_T").set_value(70)
    app.number_input(key="peso_F").set_value(20)
    app.run()
    sin_errores(app)
    assert app.session_state["ejecucion"] == r
    assert any("recalculó" in x.value for x in app.info)


def test_herramientas_no_disponibles_rechazan_el_lote():
    app = iniciar()
    app.multiselect(key="herramientas_catalogo_base.json").set_value([]).run()
    app.button(key="optimizar").click().run()
    assert not app.exception
    assert any("cobertura comercial" in x.value for x in app.error)
    assert app.session_state["ejecucion"] is None


def test_cambiar_pedidos_no_muestra_resultados_antiguos_como_nuevos():
    app = iniciar()
    app.button(key="optimizar").click().run()
    filas = [dict(f) for f in app.session_state["lineas"]]
    filas[0]["cantidad"] += 1
    app.session_state["lineas"] = filas
    app.session_state["revision_editor"] += 1
    app.run()
    sin_errores(app)
    assert any("cambiaron" in x.value for x in app.warning)
    assert not app.metric


def test_porcentajes_invalidos_no_permiten_buscar():
    app = iniciar()
    app.number_input(key="peso_C").set_value(90).run()
    assert app.button(key="optimizar").disabled
    assert any("sumar 100" in x.value for x in app.error)
