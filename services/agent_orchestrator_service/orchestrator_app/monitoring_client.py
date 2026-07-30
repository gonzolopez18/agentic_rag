"""Cliente best-effort hacia monitoring_service. Un fallo acá (servicio caído,
timeout) nunca debe romper la respuesta al usuario: se loguea y se sigue."""
from __future__ import annotations

import logging

import httpx

from common.schemas import MonitoringEvent

logger = logging.getLogger("agent_orchestrator_service.monitoring_client")


async def emit_event(*, monitoring_url: str, event: MonitoringEvent) -> None:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(f"{monitoring_url}/events", json=event.model_dump(mode="json"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo emitir evento de monitoreo (run_id=%s): %s", event.run_id, exc)
