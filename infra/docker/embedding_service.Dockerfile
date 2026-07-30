# Build context: raíz del repo.
# Único servicio del sistema con dependencias pesadas de embeddings
# (sentence-transformers/torch si EMBEDDINGS_PROVIDER=local) — todo lo demás
# le habla a este por HTTP en vez de cargar el modelo.
FROM python:3.11-slim

WORKDIR /app

COPY services/embedding_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs ./libs
COPY services/embedding_service/embedding_app ./embedding_app

ENV PYTHONPATH=/app:/app/libs
ENV PYTHONUNBUFFERED=1

EXPOSE 8007
CMD ["uvicorn", "embedding_app.main:app", "--host", "0.0.0.0", "--port", "8007"]
