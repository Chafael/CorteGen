"""Flujo completo de la app actual con el AG y el constructor rectificado."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def iniciar():
    app = AppTest.from_file(APP, default_timeout=120).run()
    app.selectbox(key="escenario").select("Catálogo base").run()
    app.number_input(key="poblacion").set_value(12)
    app.number_input(key="generaciones").set_value(3)
    return app


def esperar_busqueda(app):
    try:
        trabajo = app.session_state["trabajo_ag"]
    except KeyError:
        trabajo = None
    if trabajo is not None:
        assert trabajo.esperar(30)
        app.run()
    return app


def sin_errores(app):
    assert not app.exception, [x.value for x in app.exception]
    assert not app.error, [x.value for x in app.error]


def test_capturar_lote_optimizar_y_revisar_alternativas():
    app = iniciar()
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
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
    esperar_busqueda(app)
    sin_errores(app)
    assert len({p.pedido_id for p in app.session_state["ejecucion"].escenario.piezas}) == 3


def test_cambiar_pesos_recomienda_sin_ejecutar_el_ag():
    app = iniciar()
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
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
    esperar_busqueda(app)
    assert not app.exception
    assert any("cobertura comercial" in x.value for x in app.error)
    assert app.session_state["ejecucion"] is None


def test_cambiar_pedidos_no_muestra_resultados_antiguos_como_nuevos():
    app = iniciar()
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    filas = [dict(f) for f in app.session_state["lineas"]]
    filas[0]["cantidad"] += 1
    app.session_state["lineas"] = filas
    app.session_state["revision_editor"] += 1
    app.run()
    sin_errores(app)
    assert any("cambiaron" in x.value for x in app.warning)
    assert not next(t for t in app.tabs if t.label == "Resultados").metric


def test_porcentajes_invalidos_no_permiten_buscar():
    app = iniciar()
    app.number_input(key="peso_C").set_value(90).run()
    assert app.button(key="optimizar").disabled
    assert any("sumar 100" in x.value for x in app.error)


def pestaña(app, nombre):
    return next(t for t in app.tabs if t.label == nombre)


def test_pestanas_separan_consulta_captura_ejecucion_y_resultados():
    app = iniciar()
    for nombre in (
        "Base de conocimiento",
        "Inventario",
        "Pedidos",
        "Configuración y ejecución",
        "Resultados",
    ):
        assert pestaña(app, nombre)
    assert not pestaña(app, "Base de conocimiento").button
    assert "poblacion" not in [n.key for n in pestaña(app, "Pedidos").number_input]
    assert [b.key for b in pestaña(app, "Configuración y ejecución").button] == ["optimizar"]
    assert [b.key for b in pestaña(app, "Pedidos").button] == ["generar_pedidos"]
    assert not pestaña(app, "Resultados").selectbox
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    sin_errores(app)
    assert len(pestaña(app, "Resumen y alternativas").metric) == 4
    assert pestaña(app, "Visualización 3D").checkbox(key="vista_3d")
    assert not pestaña(app, "Plan de corte").checkbox
    assert not pestaña(app, "Configuración y ejecución").metric


def test_editar_inventario_invalida_resultado_y_nueva_ejecucion_usa_existencias():
    app = iniciar()
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    anterior = app.session_state["ejecucion"]
    key = f"inventario_{app.session_state['revision_fuente']}"
    app.session_state[key] = {
        "edited_rows": {0: {"cantidad": 2}},
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    sin_errores(app)
    assert any("cambiaron" in x.value for x in pestaña(app, "Resultados").warning)
    assert not pestaña(app, "Resultados").metric
    assert app.session_state["ejecucion"] == anterior
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    sin_errores(app)
    nuevo = app.session_state["ejecucion"]
    assert len(nuevo.escenario.inventario) == len(anterior.escenario.inventario) + 1
    # Una interacción en otra pestaña no pierde la edición ni vuelve a buscar.
    app.number_input(key="tarifa").set_value(400.0).run()
    assert app.session_state["ejecucion"] == nuevo
    assert not pestaña(app, "Resultados").warning


def test_inventario_invalido_no_se_usa_como_existencias_validas():
    app = iniciar()
    key = f"inventario_{app.session_state['revision_fuente']}"
    app.session_state[key] = {
        "edited_rows": {0: {"cantidad": 0}},
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    assert not app.exception
    assert any("entero positivo" in x.value for x in pestaña(app, "Inventario").error)
    assert app.button(key="optimizar").disabled


def test_cancelar_desde_la_interfaz_entrega_planes_completos(monkeypatch):
    from threading import Event

    from cortegen.interfaz import trabajo as modulo
    from cortegen.planificacion.verificacion import verificar_plan

    llegado, liberar = Event(), Event()
    ejecutar_original = modulo.ejecutar_ag

    def ejecutar_controlado(escenario, config, **kwargs):
        avanzar_original = kwargs["al_avanzar"]

        def avanzar(g, total):
            avanzar_original(g, total)
            if g == 0:
                llegado.set()
                assert liberar.wait(10)

        kwargs["al_avanzar"] = avanzar
        return ejecutar_original(escenario, config, **kwargs)

    monkeypatch.setattr(modulo, "ejecutar_ag", ejecutar_controlado)
    app = iniciar()
    app.number_input(key="generaciones").set_value(200)
    app.button(key="optimizar").click().run()
    try:
        assert llegado.wait(10)
        assert app.button(key="optimizar").disabled
        app.button(key="cancelar_busqueda").click().run()
        sin_errores(app)
    finally:
        liberar.set()
    esperar_busqueda(app)
    sin_errores(app)
    resultado = app.session_state["ejecucion"]
    assert resultado.motivo_parada.startswith("cancelado")
    assert resultado.evaluaciones == 12
    assert any("cancelada" in w.value for w in pestaña(app, "Resultados").warning)
    for ind in resultado.archivo:
        verificar_plan(resultado.escenario, ind.plan)


def test_materiales_y_fuentes_estan_en_consulta_y_en_resultados():
    app = iniciar()
    assert pestaña(app, "Materiales") and pestaña(app, "Fuentes documentales")
    assert "material" in app.session_state["lineas"][0]
    assert "material" in app.session_state["existencias"][0]
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    sin_errores(app)
    tablas = pestaña(app, "Plan de corte").dataframe
    assert "material_requerido" in tablas[0].value.columns
    assert "aleacion" in tablas[0].value.columns and "temple" in tablas[0].value.columns


def test_la_app_abre_con_siete_materiales_y_optimiza_el_escenario_variado():
    app = AppTest.from_file(APP, default_timeout=120).run()
    app.selectbox(key="escenario").select("Catálogo variado").run()
    materiales = pestaña(app, "Materiales").dataframe[0].value
    assert len(materiales) == 7
    assert len({f["material"] for f in app.session_state["lineas"]}) == 7
    app.number_input(key="poblacion").set_value(8)
    app.number_input(key="generaciones").set_value(2)
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    sin_errores(app)
    r = app.session_state["ejecucion"]
    assert len(r.escenario.materiales) == 7 and len(r.escenario.piezas) == 18


def test_ejemplo_inicial_muestra_autorizaciones_academicas_por_pedido():
    app = AppTest.from_file(APP, default_timeout=120).run()
    assert app.selectbox(key="escenario").value == "Ejemplo con sustituciones autorizadas"
    tabla = pestaña(app, "Material solicitado / disponible")
    assert tabla.selectbox(key="pedido_matriz_material").value
    assert any("clientes ficticios" in i.value for i in tabla.info)
    matriz = tabla.dataframe[0].value
    assert matriz.to_numpy().sum() == 12  # siete coincidencias y cinco permisos dirigidos
    app.number_input(key="poblacion").set_value(8)
    app.number_input(key="generaciones").set_value(3)
    app.button(key="optimizar").click().run()
    esperar_busqueda(app)
    sin_errores(app)
    assert "autorizacion" in pestaña(app, "Plan de corte").dataframe[0].value.columns
