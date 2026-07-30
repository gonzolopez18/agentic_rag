"""Acciones ("tools") que el agente puede ejecutar, más allá de responder
preguntas. Ejemplos ilustrativos y extensibles a acciones reales de negocio.

Cada tool se construye por request via `build_tools(role, username)`: así el
set de herramientas que se le "bindea" al LLM ya viene acotado por rol (el
usuario `public` nunca ve `list_recent_tickets`, por ejemplo), y el nivel de
detalle de una misma herramienta puede variar según quién pregunta.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from langchain_core.tools import BaseTool, tool

from common.schemas import Role
from common.settings import get_settings

from orchestrator_app.tickets_store import TicketStore

settings = get_settings()

# Inventario de ejemplo — en un sistema real esto vendría de un ERP/CRM.
_SAMPLE_INVENTORY: dict[str, dict] = {
    "PRD-001": {"name": "Router empresarial X100", "stock": 42, "cost_price": 120.5, "list_price": 199.0},
    "PRD-002": {"name": "Switch 24 puertos", "stock": 5, "cost_price": 340.0, "list_price": 520.0},
    "PRD-003": {"name": "Access Point WiFi6", "stock": 0, "cost_price": 80.0, "list_price": 135.0},
}


@lru_cache
def _get_ticket_store() -> TicketStore:
    return TicketStore(Path(settings.tickets_db_path))


def build_tools(*, role: Role, username: str) -> list[BaseTool]:
    tools: list[BaseTool] = []

    @tool
    def check_product_stock(sku: str) -> str:
        """Consulta el stock disponible de un producto por su SKU (ej. PRD-001)."""
        product = _SAMPLE_INVENTORY.get(sku.upper())
        if product is None:
            return f"No se encontró el producto con SKU '{sku}'."
        if role.at_least(Role.CREW):
            return (
                f"{product['name']} (SKU {sku.upper()}): {product['stock']} unidades en stock. "
                f"Precio de lista: ${product['list_price']:.2f}."
            )
        available = "disponible" if product["stock"] > 0 else "sin stock por el momento"
        return f"{product['name']}: {available}. Contactá a un vendedor para más detalles."

    tools.append(check_product_stock)

    @tool
    def create_support_ticket(subject: str, description: str) -> str:
        """Crea un ticket de soporte/consulta comercial para que el equipo lo gestione."""
        ticket_id = _get_ticket_store().create(username=username, subject=subject, description=description)
        return f"Ticket #{ticket_id} creado correctamente. El equipo se va a poner en contacto."

    tools.append(create_support_ticket)

    if role == Role.ADMIN:

        @tool
        def list_recent_tickets(limit: int = 10) -> str:
            """Lista los últimos tickets de soporte creados (solo admin)."""
            rows = _get_ticket_store().list_recent(limit=limit)
            if not rows:
                return "No hay tickets registrados."
            return "\n".join(
                f"#{row['id']} [{row['created_at']}] {row['username']}: {row['subject']}" for row in rows
            )

        tools.append(list_recent_tickets)

    return tools
