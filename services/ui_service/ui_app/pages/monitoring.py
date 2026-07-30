"""Dashboard de monitoreo — solo admin. Complementa a LangSmith mostrando,
sin salir de la app, qué agente respondió cada consulta, la latencia, y
cuáles quedaron marcadas por baja groundedness (posible alucinación)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui_app import api_client
from ui_app.auth_state import get_token


def render() -> None:
    st.title("Monitoreo")
    token = get_token()
    if token is None:
        st.error("Sesión no válida.")
        return

    flagged_only = st.checkbox("Mostrar solo respuestas marcadas (posibles alucinaciones)")

    try:
        runs = api_client.list_runs(token, flagged_only=flagged_only, limit=200)
    except Exception as exc:  # noqa: BLE001
        st.error(f"No se pudo obtener el historial: {exc}")
        return

    if not runs:
        st.info("Todavía no hay corridas registradas.")
        return

    df = pd.DataFrame(runs)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Corridas registradas", len(df))
    col2.metric("Marcadas por baja confianza", int(df["flagged"].sum()))
    col3.metric("Con error", int(df["error"].notna().sum()))
    try:
        total_tokens = api_client.stats_tokens(token)["total_tokens"]
        col4.metric("Tokens usados (total)", f"{total_tokens:,}".replace(",", "."))
    except Exception as exc:  # noqa: BLE001
        col4.metric("Tokens usados (total)", "—")
        st.warning(f"No se pudo obtener el uso de tokens: {exc}")

    st.subheader("Uso por agente (fallback)")
    try:
        agent_stats = api_client.stats_by_agent(token)
        if agent_stats:
            st.bar_chart(pd.DataFrame(agent_stats).set_index("agent_used"))
    except Exception as exc:  # noqa: BLE001
        st.warning(f"No se pudieron obtener las estadísticas por agente: {exc}")

    st.subheader("Corridas recientes")
    st.dataframe(df, use_container_width=True)
