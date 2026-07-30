# Build context: raíz del repo. Único proceso (junto con
# confidential_ingestion_service) con acceso de filesystem a los datos
# confidenciales — ningún otro servicio monta ese volumen.
FROM python:3.11-slim

WORKDIR /app

COPY services/confidential_mcp_server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/confidential_mcp_server/mcp_app ./mcp_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8004
CMD ["python", "-m", "mcp_app.server"]
