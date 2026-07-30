# Build context: raíz del repo.
FROM python:3.11-slim

WORKDIR /app

COPY services/monitoring_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/monitoring_service/monitoring_app ./monitoring_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8006
CMD ["uvicorn", "monitoring_app.main:app", "--host", "0.0.0.0", "--port", "8006"]
