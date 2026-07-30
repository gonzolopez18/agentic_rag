#!/usr/bin/env bash
# Levanta los 7 servicios como procesos nativos (sin Docker/Colima), usando
# el mismo .env pero pisando las URLs internas y rutas de datos para correr
# todo en localhost. Pensado para desarrollo/demo en una sola máquina.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "No existe .env — copiá .env.example a .env y completá las keys primero." >&2
  exit 1
fi

set -a
source .env
set +a

# Rutas de datos: relativas al repo en vez de absolutas de contenedor.
export PUBLIC_DOCS_DIR=./data/docs
export CONFIDENTIAL_DOCS_DIR=./data/confidential_docs
export CHROMA_PUBLIC_DIR=./data/chroma_public
export CHROMA_CONFIDENTIAL_DIR=./data/chroma_confidential
export MANIFEST_DB_PATH=./data/manifests/manifest.db
export AUTH_DB_PATH=./data/auth/auth.db
export MONITORING_DB_PATH=./data/monitoring/monitoring.db
export TICKETS_DB_PATH=./data/tickets/tickets.db

# URLs internas: localhost en vez de nombres de host de docker-compose.
export AUTH_SERVICE_URL=http://localhost:8001
export INGESTION_SERVICE_URL=http://localhost:8002
export CONFIDENTIAL_MCP_URL=http://localhost:8004/mcp
export ORCHESTRATOR_SERVICE_URL=http://localhost:8005
export MONITORING_SERVICE_URL=http://localhost:8006
export EMBEDDING_SERVICE_URL=http://localhost:8007

export PYTHONPATH="$PWD/libs:$PWD/services/auth_service:$PWD/services/embedding_service:$PWD/services/ingestion_service:$PWD/services/confidential_mcp_server:$PWD/services/agent_orchestrator_service:$PWD/services/monitoring_service:$PWD/services/ui_service"
export PYTHONUNBUFFERED=1

mkdir -p .run
PIDFILE=.run/pids
: > "$PIDFILE"

# Primer arranque de Streamlit en la máquina: pide un email de forma
# interactiva por stdin. Corrido en background se quedaría colgado
# esperando una entrada que nunca llega, así que lo salteamos de antemano.
if [ ! -f "$HOME/.streamlit/credentials.toml" ]; then
  mkdir -p "$HOME/.streamlit"
  printf '[general]\nemail = ""\n' > "$HOME/.streamlit/credentials.toml"
fi

wait_healthy() {
  local name="$1" url="$2" timeout="${3:-90}"
  echo "   esperando que $name esté sano ($url)..."
  local waited=0
  until curl -fs "$url" > /dev/null 2>&1; do
    sleep 2
    waited=$((waited + 2))
    if [ "$waited" -ge "$timeout" ]; then
      echo "   !! $name no respondió en ${timeout}s — revisá .run/${name}.log" >&2
      return 1
    fi
  done
  echo "   OK ($name, ${waited}s)"
}

python3 -m uvicorn auth_app.main:app --port 8001 > .run/auth_service.log 2>&1 &
echo "auth_service:$!" >> "$PIDFILE"

python3 -m uvicorn embedding_app.main:app --port 8007 > .run/embedding_service.log 2>&1 &
echo "embedding_service:$!" >> "$PIDFILE"

python3 -m uvicorn monitoring_app.main:app --port 8006 > .run/monitoring_service.log 2>&1 &
echo "monitoring_service:$!" >> "$PIDFILE"

wait_healthy auth_service http://localhost:8001/health 60
# embedding_service tarda más la primera vez (descarga el modelo).
wait_healthy embedding_service http://localhost:8007/health 180
wait_healthy monitoring_service http://localhost:8006/health 60

python3 -m uvicorn ingestion_app.main:app --port 8002 > .run/ingestion_service.log 2>&1 &
echo "ingestion_service:$!" >> "$PIDFILE"
wait_healthy ingestion_service http://localhost:8002/health 60

python3 -m mcp_app.server > .run/confidential_mcp_server.log 2>&1 &
echo "confidential_mcp_server:$!" >> "$PIDFILE"
sleep 3  # no expone /health HTTP normal (habla MCP), le damos un margen fijo

python3 -m uvicorn orchestrator_app.main:app --port 8005 > .run/agent_orchestrator_service.log 2>&1 &
echo "agent_orchestrator_service:$!" >> "$PIDFILE"
wait_healthy agent_orchestrator_service http://localhost:8005/health 60

streamlit run services/ui_service/ui_app/Home.py --server.port 8501 --server.address localhost \
  > .run/ui_service.log 2>&1 &
echo "ui_service:$!" >> "$PIDFILE"

echo
echo "Todo levantado. UI en http://localhost:8501"
echo "Logs en ./.run/*.log — para bajar todo: ./stop_local.sh"
