#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_HOST="127.0.0.1"
BACKEND_PORT="38000"
FRONTEND_HOST="127.0.0.1"
FRONTEND_PORT="35173"
BACKEND_PID=""
FRONTEND_PID=""
PYTHON_BIN="${PROJECT_ROOT}/.venv/bin/python"
VITE_BIN="${PROJECT_ROOT}/frontend/node_modules/vite/bin/vite.js"
BACKEND_HEALTH_URL="http://${BACKEND_HOST}:${BACKEND_PORT}/api/v1/health"
BACKEND_READY_TIMEOUT_SECONDS="60"

cleanup() {
  if [[ -n "${BACKEND_PID}" ]] && kill -0 "${BACKEND_PID}" 2>/dev/null; then
    kill "${BACKEND_PID}" 2>/dev/null || true
  fi

  if [[ -n "${FRONTEND_PID}" ]] && kill -0 "${FRONTEND_PID}" 2>/dev/null; then
    kill "${FRONTEND_PID}" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

wait_backend_ready() {
  local deadline
  deadline=$((SECONDS + BACKEND_READY_TIMEOUT_SECONDS))

  while (( SECONDS < deadline )); do
    if ! kill -0 "${BACKEND_PID}" 2>/dev/null; then
      echo "Backend process stopped before becoming ready." >&2
      exit 1
    fi

    if "${PYTHON_BIN}" -c "import json, urllib.request; data = json.load(urllib.request.urlopen('${BACKEND_HEALTH_URL}', timeout=2)); raise SystemExit(0 if data.get('status') == 'ok' else 1)" >/dev/null 2>&1; then
      return 0
    fi

    sleep 0.5
  done

  echo "Backend did not become ready within ${BACKEND_READY_TIMEOUT_SECONDS}s: ${BACKEND_HEALTH_URL}" >&2
  exit 1
}

echo "Starting backend: python -m uvicorn backend.app.main:app"
(
  cd "${PROJECT_ROOT}"
  "${PYTHON_BIN}" -m uvicorn backend.app.main:app --host "${BACKEND_HOST}" --port "${BACKEND_PORT}"
) &
BACKEND_PID="$!"

echo "Waiting for backend health check: ${BACKEND_HEALTH_URL}"
wait_backend_ready
echo "Backend is ready."

echo "Starting frontend: node node_modules/vite/bin/vite.js"
(
  cd "${PROJECT_ROOT}/frontend"
  VITE_API_PROXY_TARGET="http://${BACKEND_HOST}:${BACKEND_PORT}" node "${VITE_BIN}" --host "${FRONTEND_HOST}" --port "${FRONTEND_PORT}" --strictPort
) &
FRONTEND_PID="$!"

echo "Backend:  http://${BACKEND_HOST}:${BACKEND_PORT}"
echo "Frontend: http://${FRONTEND_HOST}:${FRONTEND_PORT}"
echo "Press Ctrl+C to stop both processes."

wait -n "${BACKEND_PID}" "${FRONTEND_PID}"
