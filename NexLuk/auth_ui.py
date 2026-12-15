"""
auth_ui.py

Pantalla de inicio de sesion y controles de usuario para Streamlit,
conectados a ServicioAuthNeon sobre Neon PostgreSQL.
"""

from __future__ import annotations

import streamlit as st

from auth_neon import ServicioAuthNeon
from db_neon import ContextoUsuarioAutenticado


@st.cache_resource
def _obtener_auth() -> ServicioAuthNeon:
    return ServicioAuthNeon()


def requerir_autenticacion() -> ContextoUsuarioAutenticado:
    """
    Valida el token activo en st.session_state contra Neon.
    Si no hay sesion valida, dibuja el formulario de acceso y detiene la ejecucion.
    """
    auth = _obtener_auth()
    token = st.session_state.get("auth_token")

    if token:
        contexto = auth.validar_sesion(token)
        if contexto is not None:
            st.session_state["auth_contexto"] = contexto
            return contexto
        st.session_state.pop("auth_token", None)
        st.session_state.pop("auth_contexto", None)

    col_izq, col_centro, col_der = st.columns([1, 1.4, 1])
    with col_centro:
        st.markdown("### NexLuk | Acceso Seguro")
        st.caption("Inicia sesion con tu cuenta autorizada para acceder a tu boveda.")

        with st.form("nexluk_login_form", clear_on_submit=False):
            username = st.text_input("Usuario", placeholder="admin")
            password = st.text_input("Contrasena", type="password")
            enviar = st.form_submit_button("Iniciar sesion", use_container_width=True)

        if enviar:
            if not username.strip() or not password:
                st.error("Ingresa tu usuario y contrasena.")
            else:
                res = auth.iniciar_sesion(username.strip(), password)
                if res.ok and res.token and res.contexto:
                    st.session_state["auth_token"] = res.token
                    st.session_state["auth_contexto"] = res.contexto
                    st.rerun()
                else:
                    st.error(res.mensaje or "Credenciales invalidas.")

    st.stop()


def renderizar_panel_usuario_sidebar(contexto: ContextoUsuarioAutenticado) -> None:
    """Muestra la sesion activa y el boton de cierre en la barra lateral."""
    with st.sidebar:
        st.divider()
        st.caption(f"Sesion activa: {contexto.username} ({contexto.rol})")
        if st.button("Cerrar sesion", key="btn_cerrar_sesion_nexluk", use_container_width=True):
            token = st.session_state.get("auth_token")
            if token:
                _obtener_auth().cerrar_sesion(
                    token,
                    usuario_id=contexto.usuario_id,
                    username=contexto.username,
                )
            st.session_state.clear()
            st.rerun()