"""Entrypoint de la UI Streamlit. La navegación se arma dinámicamente según
el rol resuelto de la sesión: un `public` (sin login) solo ve "Chat"; un
`admin` ve además "Gestión de usuarios" y "Monitoreo". Correr con:

    streamlit run ui_app/Home.py

(requiere `PYTHONPATH` incluyendo `libs/` — ver Dockerfile / README).
"""
from __future__ import annotations

import streamlit as st

from ui_app import api_client
from ui_app.auth_state import clear_session, get_role, get_user, is_authenticated, set_session
from ui_app.pages import admin_users, chat, monitoring
from common.schemas import Role

st.set_page_config(page_title="RAG Agéntico Empresarial", layout="wide")


def _render_login_sidebar() -> None:
    with st.sidebar:
        if is_authenticated():
            user = get_user()
            assert user is not None
            st.success(f"{user.display_name}\n\nRol: {user.role.value}")
            if st.button("Cerrar sesión"):
                clear_session()
                st.rerun()
            return

        st.subheader("Iniciar sesión")
        with st.form("login_form"):
            username = st.text_input("Usuario")
            password = st.text_input("Contraseña", type="password")
            submitted = st.form_submit_button("Ingresar")
        if submitted:
            try:
                login_response = api_client.login(username, password)
                set_session(login_response.access_token, login_response.user)
                st.rerun()
            except Exception:  # noqa: BLE001
                st.error("Usuario o contraseña inválidos.")
        st.caption("Sin iniciar sesión navegás como visitante (rol público).")


def main() -> None:
    _render_login_sidebar()
    role = get_role()

    # url_path explícito: las tres páginas definen su función como `render`,
    # y st.Page infiere la URL del nombre del callable si no se especifica
    # una — sin esto, las tres colisionan en la misma URL ("render").
    pages = [st.Page(chat.render, title="Chat", url_path="chat", default=True)]
    if role == Role.ADMIN:
        pages.append(st.Page(admin_users.render, title="Gestión de usuarios", url_path="usuarios"))
        pages.append(st.Page(monitoring.render, title="Monitoreo", url_path="monitoreo"))

    navigation = st.navigation(pages)
    navigation.run()


if __name__ == "__main__":
    main()
