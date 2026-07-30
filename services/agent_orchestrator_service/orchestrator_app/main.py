"""Agent Orchestrator Service — el "cerebro" agéntico: expone `POST /chat`,
que corre el grafo LangGraph completo (retrieval híbrido -> rerank ->
generación con tools -> chequeo de groundedness) respetando el rol del
usuario logueado (o `public` si no hay token), y reporta cada corrida a
monitoring_service (además del tracing automático de LangSmith).
"""
from __future__ import annotations

import os
import time
import uuid

from fastapi import Depends, FastAPI, Header

from agents_core.fallback import NoAgentsAvailableError
from common.fastapi_auth import get_optional_identity_dependency
from common.logging_config import configure_logging
from common.schemas import ChatRequest, ChatResponse, MonitoringEvent, RetrievedChunk, Role
from common.settings import get_settings

from orchestrator_app.graph import get_compiled_graph
from orchestrator_app.monitoring_client import emit_event

settings = get_settings()
logger = configure_logging("agent_orchestrator_service", settings.log_level)

# LangSmith lee las variables de entorno directamente (no via pydantic-settings),
# así que se propagan explícitamente al process env al arrancar.
os.environ.setdefault("LANGCHAIN_TRACING_V2", str(settings.langchain_tracing_v2).lower())
os.environ.setdefault("LANGCHAIN_API_KEY", settings.langchain_api_key)
os.environ.setdefault("LANGCHAIN_PROJECT", settings.langchain_project)
os.environ.setdefault("LANGCHAIN_ENDPOINT", settings.langchain_endpoint)

get_optional_identity = get_optional_identity_dependency(settings)

app = FastAPI(title="Agent Orchestrator Service")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    identity=Depends(get_optional_identity),
    authorization: str | None = Header(default=None),
) -> ChatResponse:
    role = identity.role if identity else Role.PUBLIC
    username = identity.sub if identity else "anonymous"
    raw_token = (
        authorization[len("Bearer ") :].strip()
        if authorization and authorization.startswith("Bearer ")
        else None
    )

    run_id = str(uuid.uuid4())
    start_time = time.monotonic()
    graph = get_compiled_graph()
    initial_state = {
        "run_id": run_id,
        "session_id": payload.session_id,
        "username": username,
        "role": role,
        "jwt_token": raw_token,
        "query": payload.message,
        "start_time": start_time,
        "tokens_used": 0,
    }

    error: str | None = None
    try:
        # El grafo tiene un nodo async (consulta al MCP confidencial) -> ainvoke.
        final_state = await graph.ainvoke(initial_state)
    except NoAgentsAvailableError as exc:
        logger.error("run_id=%s: se agotaron los agentes configurados: %s", run_id, exc)
        error = str(exc)
        final_state = {
            "run_id": run_id,
            "answer": "En este momento no hay agentes de IA disponibles (se agotó la cuota de todos "
            "los configurados). Por favor, intentá de nuevo en unos minutos.",
        }
    except Exception as exc:  # noqa: BLE001 - se reporta y se responde con un mensaje genérico
        logger.exception("run_id=%s: error inesperado corriendo el grafo", run_id)
        error = str(exc)
        final_state = {
            "run_id": run_id,
            "answer": "Ocurrió un error procesando tu consulta. Ya quedó registrado para revisión.",
        }

    latency_ms = final_state.get("latency_ms") or (time.monotonic() - start_time) * 1000
    sources = [RetrievedChunk(**source) for source in final_state.get("sources", [])]

    logger.info(
        "run_id=%s user=%s role=%s agente=%s flagged=%s latencia_ms=%.0f error=%s",
        run_id,
        username,
        role.value,
        final_state.get("agent_used"),
        final_state.get("flagged"),
        latency_ms,
        bool(error),
    )

    await emit_event(
        monitoring_url=settings.monitoring_service_url,
        event=MonitoringEvent(
            run_id=run_id,
            username=username,
            role=role,
            query=payload.message,
            agent_used=final_state.get("agent_used"),
            latency_ms=latency_ms,
            groundedness_score=final_state.get("groundedness_score"),
            flagged=final_state.get("flagged", False),
            error=error,
            retrieved_doc_ids=[s.doc_id for s in sources],
            used_confidential=any(s.confidential for s in sources),
            total_tokens=final_state.get("tokens_used"),
        ),
    )

    return ChatResponse(
        session_id=payload.session_id,
        answer=final_state.get("answer", ""),
        sources=sources,
        agent_used=final_state.get("agent_used"),
        groundedness_score=final_state.get("groundedness_score"),
        flagged=final_state.get("flagged", False),
        run_id=run_id,
        total_tokens=final_state.get("tokens_used"),
    )
