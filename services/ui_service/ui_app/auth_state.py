"""Manejo de la sesión de usuario en `st.session_state`."""
from __future__ import annotations

import streamlit as st

from common.schemas import Role, UserOut


def get_token() -> str | None:
    return st.session_state.get("access_token")


def get_user() -> UserOut | None:
    return st.session_state.get("user")


def get_role() -> Role:
    user = get_user()
    return user.role if user else Role.PUBLIC


def is_authenticated() -> bool:
    return get_token() is not None


def set_session(token: str, user: UserOut) -> None:
    st.session_state["access_token"] = token
    st.session_state["user"] = user


def clear_session() -> None:
    st.session_state.pop("access_token", None)
    st.session_state.pop("user", None)
