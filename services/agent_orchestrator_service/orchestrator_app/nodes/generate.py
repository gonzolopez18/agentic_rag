"""Nodo de generación: arma el prompt con el contexto recuperado, bindea las
herramientas habilitadas para el rol del usuario y resuelve un ciclo simple
de tool-calling (una ronda) antes de redactar la respuesta final.
"""
from __future__ import annotations

import logging

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from orchestrator_app.dependencies import get_agent
from orchestrator_app.state import GraphState
from orchestrator_app.tools import build_tools
from agents_core.message_utils import extract_text
from common.schemas import Role

logger = logging.getLogger("agent_orchestrator_service.generate")

_SYSTEM_TEMPLATE = """Sos el asistente virtual de la empresa. Respondés preguntas sobre \
productos técnicos y comerciales, y podés ejecutar acciones puntuales usando las \
herramientas disponibles.

Reglas:
- Respondé SOLO con información presente en el CONTEXTO de abajo o en el resultado de \
una herramienta. Si no hay información suficiente, decilo explícitamente en vez de inventar.
- El usuario tiene el rol '{role}'. Nunca reveles información marcada como interna o \
confidencial a un usuario con rol 'public', aunque el CONTEXTO la contenga por error.
- Citá la fuente de cada afirmación entre corchetes, ej: [ficha-producto.pdf].

CONTEXTO:
{context}
"""


def _format_context(docs: list[Document]) -> str:
    if not docs:
        return "(sin resultados relevantes en la base documental)"
    return "\n\n".join(f"[{doc.metadata.get('source', 'desconocido')}]\n{doc.page_content}" for doc in docs)


def generate_node(state: GraphState) -> dict:
    role: Role = state["role"]
    system = SystemMessage(
        content=_SYSTEM_TEMPLATE.format(role=role.value, context=_format_context(state.get("context_docs", [])))
    )
    human = HumanMessage(content=state["query"])

    tools = build_tools(role=role, username=state["username"])
    tools_by_name = {t.name: t for t in tools}

    agent = get_agent()
    messages: list = [system, human]

    result = agent.invoke(messages, tools=tools)
    ai_message: AIMessage = result.message  # type: ignore[assignment]
    agent_used = result.agent_used
    tokens_used = result.total_tokens
    tool_calls_made: list[str] = []

    if getattr(ai_message, "tool_calls", None):
        messages.append(ai_message)
        for call in ai_message.tool_calls:
            tool = tools_by_name.get(call["name"])
            if tool is None:
                output = f"Herramienta no disponible para tu rol: {call['name']}"
            else:
                try:
                    output = tool.invoke(call["args"])
                except Exception as exc:  # noqa: BLE001 - se informa como resultado de la tool
                    logger.exception("Error ejecutando tool '%s'", call["name"])
                    output = f"Error ejecutando la herramienta: {exc}"
            tool_calls_made.append(call["name"])
            messages.append(ToolMessage(content=str(output), tool_call_id=call["id"]))

        result = agent.invoke(messages, tools=None)
        ai_message = result.message  # type: ignore[assignment]
        agent_used = result.agent_used
        tokens_used += result.total_tokens

    return {
        "answer": extract_text(ai_message),
        "agent_used": agent_used,
        "tool_calls": tool_calls_made,
        "tokens_used": tokens_used,
    }
