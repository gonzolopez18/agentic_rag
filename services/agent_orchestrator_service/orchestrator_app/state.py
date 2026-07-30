"""Estado del grafo LangGraph. Cada nodo recibe el estado completo y
devuelve solo las claves que actualiza (merge automático de LangGraph)."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langchain_core.documents import Document

from common.schemas import Role


class GraphState(TypedDict, total=False):
    run_id: str
    session_id: str
    username: str
    role: Role
    jwt_token: str | None
    start_time: float

    query: str
    needs_retrieval: bool
    needs_confidential: bool

    retrieved_docs: list[Document]
    confidential_docs: list[Document]
    context_docs: list[Document]

    answer: str
    agent_used: str | None
    tool_calls: list[str]

    # `generate` y `groundedness_check` llaman al agente cada uno — el reducer
    # `operator.add` hace que LangGraph sume los tokens de ambos en vez de que
    # el segundo pise el valor del primero.
    tokens_used: Annotated[int, operator.add]

    groundedness_score: float | None
    flagged: bool
    unsupported_claims: list[str]

    sources: list[dict]
    latency_ms: float
    error: str | None
