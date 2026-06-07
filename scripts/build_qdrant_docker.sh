#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

docker build -f "$ROOT_DIR/vector_db/Dockerfile" -t dsassignment-qdrant-tools:latest "$ROOT_DIR"
