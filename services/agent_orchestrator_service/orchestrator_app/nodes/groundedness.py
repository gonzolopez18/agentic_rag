"""Nodo de auto-verificación (groundedness / detección de alucinaciones): le
pide al mismo agente que juzgue si la respuesta está respaldada por el
contexto recuperado. Es la pieza clave del "monitoreo interno" pedido: si el
score cae debajo del umbral, la respuesta queda marcada (`flagged`) para el
dashboard de monitoreo, sin bloquear la respuesta al usuario.
"""
from __future__ import annotations

import json
import logging

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

from orchestrator_app.dependencies import get_agent, settings
from orchestrator_app.state import GraphState
from agents_core.message_utils import extract_text

logger = logging.getLogger("agent_orchestrator_service.groundedness")

_JUDGE_PROMPT = """Evaluá si la RESPUESTA está respaldada por el CONTEXTO. Devolvé \
ÚNICAMENTE un JSON con este formato exacto, sin texto adicional ni markdown:
{{"score": <número entre 0.0 y 1.0>, "unsupported_claims": [<afirmaciones de la \
respuesta que NO están respaldadas por el contexto; lista vacía si no hay ninguna>]}}

CONTEXTO:
{context}

RESPUESTA:
{answer}
"""


def _format_context(docs: list[Document]) -> str:
    if not docs:
        return "(vacío)"
    return "\n\n".join(doc.page_content for doc in docs)


def _parse_judge_output(raw: str) -> tuple[float, list[str]]:
    cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    parsed = json.loads(cleaned)
    score = float(parsed.get("score", 0.5))
    claims = [str(c) for c in parsed.get("unsupported_claims", [])]
    return score, claims


def groundedness_node(state: GraphState) -> dict:
    if not state.get("needs_retrieval") or not state.get("context_docs"):
        # Sin contexto no hay nada que verificar (ej. un saludo sin retrieval).
        return {"groundedness_score": None, "flagged": False, "unsupported_claims": [], "tokens_used": 0}

    prompt = _JUDGE_PROMPT.format(
        context=_format_context(state["context_docs"]), answer=state["answer"]
    )
    agent = get_agent()
    try:
        result = agent.invoke([SystemMessage(content=prompt), HumanMessage(content="Evaluá.")])
        score, claims = _parse_judge_output(extract_text(result.message))
    except Exception as exc:  # noqa: BLE001 - un fallo acá no debe romper la respuesta al usuario
        logger.warning("No se pudo evaluar groundedness: %s", exc)
        return {"groundedness_score": None, "flagged": False, "unsupported_claims": [], "tokens_used": 0}

    flagged = score < settings.groundedness_threshold
    if flagged:
        logger.warning("Respuesta marcada por baja groundedness (score=%.2f): %s", score, claims)
    return {
        "groundedness_score": score,
        "flagged": flagged,
        "unsupported_claims": claims,
        "tokens_used": result.total_tokens,
    }
