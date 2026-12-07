"""Panel reactivo: consultar/cancelar un trabajo no bloquea el resto de la app."""

import streamlit as st


@st.fragment(run_every=0.5)
def mostrar_progreso():
    trabajo = st.session_state.get("trabajo_ag")
    if trabajo is None:
        return
    estado = trabajo.estado()
    if estado["terminado"]:
        if estado["error"] is not None:
            st.session_state.error_busqueda = estado["error"]
        else:
            st.session_state.ejecucion = estado["resultado"]
            st.session_state.firma_ejecucion = trabajo.firma
            st.session_state.pop("plan_seleccionado", None)
            st.session_state.error_busqueda = None
        st.session_state.trabajo_ag = None
        st.rerun()
    generacion = estado["generacion"]
    st.progress(
        max(0, generacion) / trabajo.generaciones
        if trabajo.generaciones
        else (1.0 if generacion >= 0 else 0.0),
        text="Preparando población inicial…"
        if generacion < 0
        else f"Generación {generacion} de {trabajo.generaciones}",
    )
    st.caption(
        "Puedes consultar otras pestañas. Cancelar conserva los planes completos al terminar la generación en curso."
    )
    if st.button(
        "Cancelar búsqueda", key="cancelar_busqueda", disabled=estado["cancelacion_solicitada"]
    ):
        trabajo.cancelar()
        st.rerun()
    if estado["cancelacion_solicitada"]:
        st.info("Cancelación solicitada. Terminando la generación en curso…")
