#!/usr/bin/env bash
# RVC Portable - setup macOS (doppio clic da Finder).
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
set -u
"$SCRIPT_DIR/../linux/setup.sh" "$@"
STATUS=$?

if [ -t 0 ]; then
    read -r -p "Premi Invio per chiudere..." _ || true
fi
exit $STATUS
