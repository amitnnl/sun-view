#!/usr/bin/env sh
set -eu

echo "[SunView Backend] Running Alembic database migrations..."
alembic upgrade head

if [ "${RUN_BOOTSTRAP_SEED:-false}" = "true" ]; then
  echo "[SunView Backend] Running idempotent RBAC & tax seed..."
  python -m app.seeds.run
fi

echo "[SunView Backend] Starting Uvicorn ASGI server..."
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers "${UVICORN_WORKERS:-2}" \
  --proxy-headers \
  --forwarded-allow-ips="*"
