#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ACTION="${1:-up}"

ensure_docker_running() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "Error: docker CLI is not installed. Please install Docker Desktop first."
    exit 1
  fi

  # Prefer local Docker Desktop context when present
  if docker context ls --format '{{.Name}}' 2>/dev/null | grep -qx "desktop-linux"; then
    docker context use desktop-linux >/dev/null 2>&1 || true
  fi

  if ! docker info >/dev/null 2>&1; then
    if [[ "$(uname -s)" == "Darwin" ]] && [ -d "/Applications/Docker.app" ]; then
      echo "Docker daemon is not running. Starting Docker Desktop..."
      open -a Docker
      for _ in $(seq 1 30); do
        if docker info >/dev/null 2>&1; then
          break
        fi
        sleep 2
      done
    fi
  fi

  if ! docker info >/dev/null 2>&1; then
    echo "Error: Could not connect to the local Docker daemon."
    exit 1
  fi

  if ! docker compose version >/dev/null 2>&1; then
    echo "Error: 'docker compose' plugin is required."
    exit 1
  fi
}

ensure_env_file() {
  if [ ! -f "$ROOT_DIR/.env" ]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo "Created .env from .env.example"
  fi
}

get_env_val() {
  local key="$1"
  local default_val="$2"
  local val
  val="$(grep -E "^${key}=" "$ROOT_DIR/.env" | tail -n 1 | cut -d '=' -f 2- || true)"
  echo "${val:-$default_val}"
}

ensure_docker_running
ensure_env_file

case "$ACTION" in
  up|start)
    echo "Connected to local Docker context: $(docker context show)"
    echo "Building and starting AutoCare Intelligence containers..."
    docker compose up -d --build

    FRONTEND_PORT="$(get_env_val FRONTEND_PORT 3000)"
    BACKEND_PORT="$(get_env_val BACKEND_PORT 8000)"
    AIRFLOW_PORT="$(get_env_val AIRFLOW_PORT 8080)"
    MINIO_CONSOLE_PORT="$(get_env_val MINIO_CONSOLE_PORT 9001)"
    SPARK_UI_PORT="$(get_env_val SPARK_UI_PORT 8081)"
    POSTGRES_UI_PORT="$(get_env_val POSTGRES_UI_PORT 8083)"
    KAFKA_UI_PORT="$(get_env_val KAFKA_UI_PORT 8084)"

    echo "Waiting for backend health check at http://localhost:${BACKEND_PORT}/api/health ..."
    for _ in $(seq 1 60); do
      if curl -sf "http://localhost:${BACKEND_PORT}/api/health" >/dev/null 2>&1; then
        break
      fi
      sleep 2
    done

    echo ""
    echo "AutoCare Intelligence is running in local Docker:"
    echo "  - Dashboard (Frontend):    http://localhost:${FRONTEND_PORT}"
    echo "  - API Docs (Backend):      http://localhost:${BACKEND_PORT}/docs"
    echo "  - Airflow UI:              http://localhost:${AIRFLOW_PORT}"
    echo "  - MinIO Console:           http://localhost:${MINIO_CONSOLE_PORT}"
    echo "  - Spark Master Web UI:     http://localhost:${SPARK_UI_PORT}"
    echo "  - PostgreSQL UI (Adminer): http://localhost:${POSTGRES_UI_PORT}"
    echo "  - Kafka Web UI:            http://localhost:${KAFKA_UI_PORT}"
    echo ""
    docker compose ps
    ;;
  down|stop)
    docker compose down
    ;;
  status|ps)
    docker compose ps
    ;;
  logs)
    shift || true
    docker compose logs -f "${@:-}"
    ;;
  *)
    echo "Usage: $0 {up|down|status|logs [service]}"
    exit 1
    ;;
esac
