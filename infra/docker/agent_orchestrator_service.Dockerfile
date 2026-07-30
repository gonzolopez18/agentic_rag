# Build context: raíz del repo.
# Nota: sentence-transformers trae torch como dependencia -> imagen pesada.
# Para reducir tamaño en un build real, instalar el wheel CPU-only de torch
# desde https://download.pytorch.org/whl/cpu antes de este requirements.txt.
FROM python:3.11-slim

WORKDIR /app

COPY services/agent_orchestrator_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/agent_orchestrator_service/orchestrator_app ./orchestrator_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8005
CMD ["uvicorn", "orchestrator_app.main:app", "--host", "0.0.0.0", "--port", "8005"]
