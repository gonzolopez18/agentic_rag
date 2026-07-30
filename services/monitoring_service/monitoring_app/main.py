"""Monitoring Service — recibe eventos del orquestador (una fila por
consulta: agente usado, latencia, score de groundedness, si quedó marcada
como sospechosa de alucinación, errores) y los expone para el dashboard
admin de la UI. Complementa (no reemplaza) el tracing nativo de LangSmith.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Query, status

from common.fastapi_auth import get_role_dependency
from common.logging_config import configure_logging
from common.schemas import MonitoringEvent, Role
from common.settings import get_settings

from monitoring_app.db import MonitoringDB

settings = get_settings()
logger = configure_logging("monitoring_service", settings.log_level)
require_admin = get_role_dependency(settings, Role.ADMIN)

db: MonitoringDB | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db
    db = MonitoringDB(Path(settings.monitoring_db_path))
    yield


app = FastAPI(title="Monitoring Service", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/events", status_code=status.HTTP_201_CREATED)
def record_event(event: MonitoringEvent) -> dict:
    # Sin auth: es tráfico interno servicio-a-servicio (orquestador -> acá),
    # no expuesto a usuarios finales; el aislamiento lo da la red de docker-compose.
    assert db is not None
    db.insert_event(event)
    if event.flagged:
        logger.warning("Run %s marcado por groundedness bajo (score=%s)", event.run_id, event.groundedness_score)
    if event.error:
        logger.error("Run %s terminó en error: %s", event.run_id, event.error)
    return {"status": "recorded"}


@app.get("/runs")
def list_runs(
    flagged_only: bool = Query(False),
    limit: int = Query(100, le=500),
    _: Role = Depends(require_admin),
) -> list[dict]:
    assert db is not None
    return [dict(row) for row in db.list_runs(flagged_only=flagged_only, limit=limit)]


@app.get("/stats/agents")
def stats_by_agent(_: Role = Depends(require_admin)) -> list[dict]:
    assert db is not None
    return [dict(row) for row in db.stats_by_agent()]


@app.get("/stats/errors")
def stats_errors(_: Role = Depends(require_admin)) -> dict:
    assert db is not None
    return {"error_count": db.error_count()}


@app.get("/stats/tokens")
def stats_tokens(_: Role = Depends(require_admin)) -> dict:
    assert db is not None
    return {"total_tokens": db.total_tokens_sum()}
