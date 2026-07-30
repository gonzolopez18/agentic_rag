"""Construcción del grafo LangGraph agéntico.

router -> hybrid_retrieve -> confidential_retrieve -> rerank -> generate
       -> groundedness_check -> respond

`confidential_retrieve` corre siempre pero es un no-op (no golpea la red)
salvo que el router haya marcado `needs_confidential=True` — ver
app/nodes/confidential_retrieve.py. Al haber un nodo async en el grafo, se
debe invocar con `.ainvoke()` (ver app/main.py).
"""
from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, StateGraph

from orchestrator_app.nodes.confidential_retrieve import confidential_retrieve_node
from orchestrator_app.nodes.generate import generate_node
from orchestrator_app.nodes.groundedness import groundedness_node
from orchestrator_app.nodes.rerank import rerank_node
from orchestrator_app.nodes.respond import respond_node
from orchestrator_app.nodes.retrieve import hybrid_retrieve_node
from orchestrator_app.nodes.router import route_node
from orchestrator_app.state import GraphState


def _build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("router", route_node)
    graph.add_node("hybrid_retrieve", hybrid_retrieve_node)
    graph.add_node("confidential_retrieve", confidential_retrieve_node)
    graph.add_node("rerank", rerank_node)
    graph.add_node("generate", generate_node)
    graph.add_node("groundedness_check", groundedness_node)
    graph.add_node("respond", respond_node)

    graph.set_entry_point("router")
    graph.add_edge("router", "hybrid_retrieve")
    graph.add_edge("hybrid_retrieve", "confidential_retrieve")
    graph.add_edge("confidential_retrieve", "rerank")
    graph.add_edge("rerank", "generate")
    graph.add_edge("generate", "groundedness_check")
    graph.add_edge("groundedness_check", "respond")
    graph.add_edge("respond", END)

    return graph.compile()


@lru_cache
def get_compiled_graph():
    return _build_graph()
