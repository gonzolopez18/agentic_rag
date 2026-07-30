#!/usr/bin/env bash
# Baja los procesos levantados por run_local.sh.
set -euo pipefail
cd "$(dirname "$0")"

PIDFILE=.run/pids

if [ ! -f "$PIDFILE" ]; then
  echo "No hay nada corriendo (no existe $PIDFILE)."
  exit 0
fi

while IFS=: read -r name pid; do
  if kill -0 "$pid" 2>/dev/null; then
    echo "-> deteniendo $name (pid $pid)"
    kill "$pid" 2>/dev/null || true
  fi
done < "$PIDFILE"

rm -f "$PIDFILE"
echo "Listo."
