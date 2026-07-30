"""Nodo router: decide si la consulta amerita retrieval y/o consulta al
canal confidencial. Heurística simple y explícita (en vez de otra llamada a
LLM) para no gastar tokens/latencia en decidir algo que un patrón cubre bien;
queda documentado como punto de extensión si se necesita un router más fino.
"""
from __future__ import annotations

import re

from common.schemas import Role
from orchestrator_app.state import GraphState

_GREETING_PATTERN = re.compile(
    r"^\s*(hola|buenas|buen[oa]s?\s+d[ií]as|buenas\s+tardes|buenas\s+noches|gracias|chau|adi[oó]s)[\s!.,¡]*$",
    re.IGNORECASE,
)

_CONFIDENTIAL_KEYWORDS = (
    "confidencial",
    "interno",
    "precio de costo",
    "costo real",
    "margen",
    "contrato",
    "descuento especial",
    "condiciones comerciales internas",
)


def route_node(state: GraphState) -> dict:
    query = state["query"]
    role: Role = state["role"]

    needs_retrieval = not bool(_GREETING_PATTERN.match(query))
    needs_confidential = role.at_least(Role.CREW) and any(
        kw in query.lower() for kw in _CONFIDENTIAL_KEYWORDS
    )
    return {"needs_retrieval": needs_retrieval, "needs_confidential": needs_confidential}
