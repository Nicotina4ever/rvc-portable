#!/bin/bash
# RVC Portable - doppio click su macOS: apre il Terminale e avvia l'app.
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$SCRIPT_DIR/../linux/run.sh" "$@"
