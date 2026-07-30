from __future__ import annotations

from common.schemas import Role
from orchestrator_app.nodes.router import route_node


def test_greeting_skips_retrieval():
    result = route_node({"query": "Buenas tardes!", "role": Role.PUBLIC})
    assert result["needs_retrieval"] is False


def test_real_question_needs_retrieval():
    result = route_node({"query": "¿Qué stock tiene el router X100?", "role": Role.PUBLIC})
    assert result["needs_retrieval"] is True


def test_public_never_triggers_confidential_even_with_keyword():
    result = route_node({"query": "Necesito el precio de costo interno", "role": Role.PUBLIC})
    assert result["needs_confidential"] is False


def test_crew_triggers_confidential_with_keyword():
    result = route_node({"query": "Necesito el precio de costo interno", "role": Role.CREW})
    assert result["needs_confidential"] is True


def test_crew_without_keyword_does_not_trigger_confidential():
    result = route_node({"query": "¿Qué colores tiene el router X100?", "role": Role.CREW})
    assert result["needs_confidential"] is False


def test_admin_triggers_confidential_with_keyword():
    result = route_node({"query": "Mostrame el contrato con el proveedor", "role": Role.ADMIN})
    assert result["needs_confidential"] is True
