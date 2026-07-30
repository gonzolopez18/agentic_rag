"""Página de chat — disponible para cualquier rol (public/crew/admin); lo
que cambia es qué documentos/acciones puede usar el orquestador según el rol."""
from __future__ import annotations

import uuid

import streamlit as st

from ui_app import api_client
from ui_app.auth_state import get_role, get_token


def render() -> None:
    st.title("Chat")
    st.caption(f"Rol actual: {get_role().value}")

    if "session_id" not in st.session_state:
        st.session_state["session_id"] = str(uuid.uuid4())
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    for entry in st.session_state["chat_history"]:
        with st.chat_message(entry["role"]):
            st.markdown(entry["content"])
            if entry.get("sources"):
                with st.expander("Fuentes"):
                    for src in entry["sources"]:
                        st.markdown(f"- **{src['source']}** (score={src['score']:.2f})")
            if entry.get("flagged"):
                st.warning("Esta respuesta fue marcada por baja confianza (posible alucinación).")

    prompt = st.chat_input("Escribí tu consulta...")
    if not prompt:
        return

    st.session_state["chat_history"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Pensando..."):
            try:
                response = api_client.send_chat(get_token(), st.session_state["session_id"], prompt)
            except Exception as exc:  # noqa: BLE001
                st.error(f"No se pudo obtener respuesta: {exc}")
                return

            st.markdown(response.answer)
            if response.sources:
                with st.expander("Fuentes"):
                    for src in response.sources:
                        st.markdown(f"- **{src.source}** (score={src.score:.2f})")
            if response.flagged:
                st.warning("Esta respuesta fue marcada por baja confianza (posible alucinación).")

    st.session_state["chat_history"].append(
        {
            "role": "assistant",
            "content": response.answer,
            "sources": [s.model_dump() for s in response.sources],
            "flagged": response.flagged,
        }
    )
