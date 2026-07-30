# Build context: raíz del repo (necesita libs/ + services/ingestion_service/).
FROM python:3.11-slim

WORKDIR /app

COPY services/ingestion_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/ingestion_service/ingestion_app ./ingestion_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8002
CMD ["uvicorn", "ingestion_app.main:app", "--host", "0.0.0.0", "--port", "8002"]
