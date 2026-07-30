# Build context: raíz del repo. La UI no monta ningún volumen de datos:
# solo habla HTTP con auth_service, agent_orchestrator_service y
# monitoring_service — nunca toca Chroma ni las carpetas de documentos.
FROM python:3.11-slim

WORKDIR /app

COPY services/ui_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/ui_service/ui_app ./ui_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8501
CMD ["streamlit", "run", "ui_app/Home.py", "--server.address=0.0.0.0", "--server.port=8501"]
