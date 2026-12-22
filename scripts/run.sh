#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m uvicorn app.main:app --host "${AGENT_HOST:-127.0.0.1}" --port "${AGENT_PORT:-8010}"
