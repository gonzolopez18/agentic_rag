"""`orchestrator_app.tools` lee `settings` a nivel de módulo y cachea el
TicketStore con `lru_cache`; para aislar cada test se reemplaza
`_get_ticket_store` por una instancia fresca apuntando a un tmp_path."""
from __future__ import annotations

import pytest

from common.schemas import Role
from orchestrator_app import tools as tools_module
from orchestrator_app.tickets_store import TicketStore


@pytest.fixture(autouse=True)
def _isolated_ticket_store(tmp_path, monkeypatch):
    store = TicketStore(tmp_path / "tickets.db")
    monkeypatch.setattr(tools_module, "_get_ticket_store", lambda: store)
    return store


def _tool_by_name(built_tools, name: str):
    return next(t for t in built_tools if t.name == name)


def test_public_role_gets_generic_stock_message():
    built = tools_module.build_tools(role=Role.PUBLIC, username="visitante")
    result = _tool_by_name(built, "check_product_stock").invoke({"sku": "PRD-002"})
    assert "unidades" not in result
    assert "disponible" in result.lower()


def test_crew_role_gets_exact_stock_numbers():
    built = tools_module.build_tools(role=Role.CREW, username="crew1")
    result = _tool_by_name(built, "check_product_stock").invoke({"sku": "PRD-002"})
    assert "5 unidades" in result


def test_unknown_sku_returns_not_found_message():
    built = tools_module.build_tools(role=Role.ADMIN, username="admin")
    result = _tool_by_name(built, "check_product_stock").invoke({"sku": "NOPE"})
    assert "no se encontró" in result.lower()


def test_list_recent_tickets_only_available_for_admin():
    public_names = {t.name for t in tools_module.build_tools(role=Role.PUBLIC, username="visitante")}
    crew_names = {t.name for t in tools_module.build_tools(role=Role.CREW, username="crew1")}
    admin_names = {t.name for t in tools_module.build_tools(role=Role.ADMIN, username="admin")}

    assert "list_recent_tickets" not in public_names
    assert "list_recent_tickets" not in crew_names
    assert "list_recent_tickets" in admin_names


def test_create_support_ticket_persists_and_admin_can_list_it():
    crew_tools = tools_module.build_tools(role=Role.CREW, username="crew1")
    result = _tool_by_name(crew_tools, "create_support_ticket").invoke(
        {"subject": "Consulta", "description": "Necesito ayuda"}
    )
    assert "Ticket #" in result

    admin_tools = tools_module.build_tools(role=Role.ADMIN, username="admin")
    listing = _tool_by_name(admin_tools, "list_recent_tickets").invoke({})
    assert "crew1" in listing
    assert "Consulta" in listing
