#!/usr/bin/env bash
# RVC Portable - setup/verifica ambiente (Linux/macOS). Runtime unificato: Python 3.12.
#
#   scripts/linux/setup.sh                  installa (Linux: torch PyPI/CUDA 12; macOS: PyPI/MPS)
#   scripts/linux/setup.sh --profile cpu    forza CPU (torch CPU)
#   scripts/linux/setup.sh --profile cuda118
#   scripts/linux/setup.sh --profile cpu --no-training   niente matplotlib/pesi training
#   scripts/linux/setup.sh --check          solo verifica
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

PY="$(command -v python3.12 || true)"
if [ -z "$PY" ]; then
    echo "Serve Python 3.12 (runtime unificato: torch 2.7, transformers 4.57, RVC 3.12)." >&2
    if [ "$(uname -s)" = "Darwin" ]; then
        echo "Installa Python 3.12 da https://www.python.org/downloads/ oppure usa l'app gia' pronta" >&2
        echo "RVC-Portable-macOS (vedi docs/INSTALL-MACOS.md)." >&2
    else
        echo "Installa python3.12 (es. sudo apt install python3.12 python3.12-venv)." >&2
    fi
    exit 1
fi

# Se l'utente chiede solo la verifica, non installare nulla.
CHECK_ONLY=0
for arg in "$@"; do
    if [ "$arg" = "--check" ]; then CHECK_ONLY=1; fi
done

if [ "$CHECK_ONLY" -eq 0 ]; then
    "$PY" tools/bootstrap.py --install "$@"
fi
"$PY" tools/bootstrap.py --check

if [ -t 0 ]; then
    read -r -p "Premi Invio per chiudere..." _ || true
fi
