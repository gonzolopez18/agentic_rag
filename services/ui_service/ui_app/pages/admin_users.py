"""Página de administración de usuarios — solo visible/accesible para admin
(el propio Home.py ni siquiera la agrega a la navegación para otros roles)."""
from __future__ import annotations

import streamlit as st

from ui_app import api_client
from ui_app.auth_state import get_token
from common.schemas import Role, UserCreate


def render() -> None:
    st.title("Gestión de usuarios")
    token = get_token()
    if token is None:
        st.error("Sesión no válida.")
        return

    st.subheader("Crear usuario")
    with st.form("create_user_form", clear_on_submit=True):
        username = st.text_input("Usuario")
        display_name = st.text_input("Nombre visible")
        password = st.text_input("Contraseña", type="password")
        role = st.selectbox("Rol", options=[Role.CREW, Role.ADMIN], format_func=lambda r: r.value)
        submitted = st.form_submit_button("Crear")

    if submitted:
        try:
            payload = UserCreate(username=username, display_name=display_name, password=password, role=role)
            api_client.create_user(token, payload)
            st.success(f"Usuario '{username}' creado correctamente.")
        except Exception as exc:  # noqa: BLE001
            st.error(f"No se pudo crear el usuario: {exc}")

    st.subheader("Usuarios existentes")
    try:
        users = api_client.list_users(token)
    except Exception as exc:  # noqa: BLE001
        st.error(f"No se pudo obtener la lista de usuarios: {exc}")
        return

    st.dataframe(
        [
            {"Usuario": u.username, "Nombre": u.display_name, "Rol": u.role.value, "Creado": u.created_at}
            for u in users
        ],
        use_container_width=True,
    )

    st.subheader("Reindexar documentos")
    st.caption(
        "Procesa documentos nuevos o modificados desde la última corrida (no reprocesa los que no cambiaron)."
    )
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Reindexar públicos"):
            try:
                result = api_client.reindex_public(token)
                st.success(
                    f"Procesados: {len(result['processed'])} · "
                    f"Sin cambios: {result['skipped_unchanged']} · "
                    f"Eliminados: {len(result['removed'])} · "
                    f"Errores: {len(result['errors'])}"
                )
                if result["errors"]:
                    st.json(result["errors"])
            except Exception as exc:  # noqa: BLE001
                st.error(f"No se pudo reindexar: {exc}")

    with col2:
        if st.button("Reindexar confidenciales"):
            try:
                result = api_client.reindex_confidential(token)
                st.success(
                    f"Procesados: {len(result['processed'])} · "
                    f"Sin cambios: {result['skipped_unchanged']} · "
                    f"Eliminados: {len(result['removed'])} · "
                    f"Errores: {len(result['errors'])}"
                )
                if result["errors"]:
                    st.json(result["errors"])
            except Exception as exc:  # noqa: BLE001
                st.error(f"No se pudo reindexar: {exc}")
