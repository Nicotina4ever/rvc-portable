#!/usr/bin/env bash
# RVC Portable - launcher Linux/macOS.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

PY=""
for candidate in "./runtime/bin/python3" "./.venv/bin/python3"; do
    if [ -x "$candidate" ]; then
        PY="$candidate"
        break
    fi
done
if [ -z "$PY" ]; then
    echo "Runtime non installato: esegui prima scripts/linux/setup.sh" >&2
    echo "  scripts/linux/setup.sh                 # macOS / Linux" >&2
    echo "  scripts/linux/setup.sh --profile cpu   # senza GPU" >&2
    exit 1
fi

exec "$PY" launch.py "$@"
