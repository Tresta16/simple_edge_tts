#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_PATH="${PROJECT_ROOT}/config/app.yml"
FRONTEND_ROOT="${PROJECT_ROOT}/frontend"
PYTHON_BIN="${PROJECT_ROOT}/.venv/bin/python"
VITE_BIN="${FRONTEND_ROOT}/node_modules/vite/bin/vite.js"
BACKEND_PID=""
FRONTEND_PID=""

read_config_value() {
  local key="$1"
  local default_value="$2"

  if [[ ! -f "${CONFIG_PATH}" ]]; then
    printf '%s\n' "${default_value}"
    return 0
  fi

  local value
  value="$(awk -v key="${key}" '
    $0 ~ "^[[:space:]]*" key "[[:space:]]*:" {
      value = $0
      sub("^[[:space:]]*" key "[[:space:]]*:[[:space:]]*", "", value)
      sub("[[:space:]]+#.*$", "", value)
      sub("^[[:space:]]*", "", value)
      sub("[[:space:]]*$", "", value)

      if (value ~ /^".*"$/ || value ~ /^\047.*\047$/) {
        value = substr(value, 2, length(value) - 2)
      }

      print value
      exit
    }
  ' "${CONFIG_PATH}")"

  if [[ -n "${value}" ]]; then
    printf '%s\n' "${value}"
  else
    printf '%s\n' "${default_value}"
  fi
}

assert_file_exists() {
  local path="$1"
  local install_hint="$2"

  if [[ ! -f "${path}" ]]; then
    echo "Missing required file: ${path}. ${install_hint}" >&2
    exit 1
  fi
}

cleanup() {
  if [[ -n "${BACKEND_PID}" ]] && kill -0 "${BACKEND_PID}" 2>/dev/null; then
    kill "${BACKEND_PID}" 2>/dev/null || true
  fi

  if [[ -n "${FRONTEND_PID}" ]] && kill -0 "${FRONTEND_PID}" 2>/dev/null; then
    kill "${FRONTEND_PID}" 2>/dev/null || true
  fi
}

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

wait_preview_processes() {
  while true; do
    if ! kill -0 "${BACKEND_PID}" 2>/dev/null; then
      wait "${BACKEND_PID}"
      exit $?
    fi

    if ! kill -0 "${FRONTEND_PID}" 2>/dev/null; then
      wait "${FRONTEND_PID}"
      exit $?
    fi

    sleep 1
  done
}

trap cleanup EXIT INT TERM

BACKEND_HOST="$(read_config_value "backend_host" "127.0.0.1")"
BACKEND_PORT="$(read_config_value "backend_port" "38000")"
FRONTEND_HOST="$(read_config_value "frontend_host" "127.0.0.1")"
FRONTEND_PORT="$(read_config_value "frontend_port" "35173")"
DATABASE_URL="$(read_config_value "database_url" "sqlite:///data/tts_app.db")"
REBUILD_FRONTEND="$(read_config_value "rebuild_on_start" "true")"
BACKEND_READY_TIMEOUT_SECONDS="$(read_config_value "backend_ready_timeout_seconds" "60")"
API_BASE_URL="http://${BACKEND_HOST}:${BACKEND_PORT}"
FRONTEND_ORIGIN="http://${FRONTEND_HOST}:${FRONTEND_PORT}"
BACKEND_HEALTH_URL="${API_BASE_URL}/api/v1/health"

assert_file_exists "${PYTHON_BIN}" "Run 'uv sync' first."
assert_file_exists "${VITE_BIN}" "Run 'npm install' in frontend first."

export TTS_DATABASE_URL="${DATABASE_URL}"
export TTS_FRONTEND_ORIGINS="[\"${FRONTEND_ORIGIN}\"]"
export VITE_API_BASE_URL="${API_BASE_URL}"

if [[ "${REBUILD_FRONTEND}" == "true" ]]; then
  echo "Building frontend with VITE_API_BASE_URL=${API_BASE_URL}"
  npm --prefix "${FRONTEND_ROOT}" run build
fi

echo "Starting backend: ${API_BASE_URL}"
(
  cd "${PROJECT_ROOT}"
  "${PYTHON_BIN}" -m uvicorn backend.app.main:app --host "${BACKEND_HOST}" --port "${BACKEND_PORT}"
) &
BACKEND_PID="$!"

echo "Waiting for backend health check: ${BACKEND_HEALTH_URL}"
wait_backend_ready
echo "Backend is ready."

echo "Starting frontend preview: ${FRONTEND_ORIGIN}"
(
  cd "${FRONTEND_ROOT}"
  node "${VITE_BIN}" preview --host "${FRONTEND_HOST}" --port "${FRONTEND_PORT}" --strictPort
) &
FRONTEND_PID="$!"

echo "Backend:  ${API_BASE_URL}"
echo "Frontend: ${FRONTEND_ORIGIN}"
echo "Press Ctrl+C to stop both processes."

wait_preview_processes
