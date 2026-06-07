#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RUN_SUFFIX="$(date +%s%N)"
TEST_ENV="${TMPDIR:-/tmp}/qdrant-test-${RUN_SUFFIX}.env"
PROJECT_NAME="qdrant_test_${RUN_SUFFIX}"

cleanup() {
  docker compose -p "$PROJECT_NAME" --env-file "$TEST_ENV" -f "$ROOT_DIR/vector_db/docker-compose.yml" down -v >/dev/null 2>&1 || true
  docker ps -aq --filter "label=com.docker.compose.project=$PROJECT_NAME" | xargs -r docker rm -f >/dev/null 2>&1 || true
  docker volume ls -q --filter "label=com.docker.compose.project=$PROJECT_NAME" | xargs -r docker volume rm >/dev/null 2>&1 || true
  docker network ls -q --filter "label=com.docker.compose.project=$PROJECT_NAME" | xargs -r docker network rm >/dev/null 2>&1 || true
  rm -f "$TEST_ENV"
}

trap cleanup EXIT

python - <<'PY' "$ROOT_DIR/vector_db/.env" "$TEST_ENV" "$RUN_SUFFIX"
from pathlib import Path
import sys

base_env = Path(sys.argv[1]).read_text()
run_suffix = int(sys.argv[3])
replacements = {
    "QDRANT_CONTAINER_NAME=dsassignment-qdrant": f"QDRANT_CONTAINER_NAME=dsassignment-qdrant-{run_suffix}",
    "QDRANT_HTTP_PORT=6333": f"QDRANT_HTTP_PORT={6300 + (run_suffix % 100)}",
    "QDRANT_GRPC_PORT=6334": f"QDRANT_GRPC_PORT={6400 + (run_suffix % 100)}",
}

for old, new in replacements.items():
    base_env = base_env.replace(old, new)

Path(sys.argv[2]).write_text(base_env)
PY

docker compose -p "$PROJECT_NAME" --env-file "$TEST_ENV" -f "$ROOT_DIR/vector_db/docker-compose.yml" --profile test up --build --abort-on-container-exit qdrant-tests
