#!/usr/bin/env bash
# RVC Portable - setup/verifica ambiente (Linux/macOS).
#
#   ./setup.sh                  installa (auto: CUDA se disponibile, altrimenti CPU)
#   ./setup.sh --profile cpu    forza CPU
#   ./setup.sh --profile cuda118
#   ./setup.sh --check          solo verifica
set -euo pipefail
cd "$(dirname "$0")"

PY="$(command -v python3.10 || true)"
if [ -z "$PY" ]; then
    echo "Serve Python 3.10 (esatto): i pin del motore (numpy 1.23.5, numba 0.56, fairseq 0.12.2)" >&2
    echo "non hanno wheel per 3.11/3.12." >&2
    if [ "$(uname -s)" = "Darwin" ]; then
        echo "Installa Python 3.10 da https://www.python.org/downloads/ oppure usa l'app gia' pronta" >&2
        echo "RVC-Portable-macOS (vedi docs/INSTALL-MACOS.md)." >&2
    else
        echo "Installa python3.10 (es. sudo apt install python3.10 python3.10-venv)." >&2
    fi
    exit 1
fi

# Se l'utente chiede solo la verifica, non installare nulla.
CHECK_ONLY=0
for arg in "$@"; do
    if [ "$arg" = "--check" ]; then CHECK_ONLY=1; fi
done

if [ "$CHECK_ONLY" -eq 0 ]; then
    if [ "$(uname -s)" = "Darwin" ] && ! xcode-select -p >/dev/null 2>&1; then
        echo "Mancano gli Xcode Command Line Tools: esegui  xcode-select --install  e rilancia ./setup.sh." >&2
        echo "Servono solo per compilare fairseq e pyworld: niente Homebrew, pkg-config o ffmpeg." >&2
        exit 1
    fi
    "$PY" tools/bootstrap.py --install "$@"
fi
"$PY" tools/bootstrap.py --check

if [ -t 0 ]; then
    read -r -p "Premi Invio per chiudere..." _ || true
fi
