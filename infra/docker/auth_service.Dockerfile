# Build context: raíz del repo (necesita libs/ + services/auth_service/).
FROM python:3.11-slim

WORKDIR /app

COPY services/auth_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/auth_service/auth_app ./auth_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8001
CMD ["uvicorn", "auth_app.main:app", "--host", "0.0.0.0", "--port", "8001"]
