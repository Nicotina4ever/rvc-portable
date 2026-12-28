#!/usr/bin/env bash
# RVC Portable - setup TTS SPERIMENTALE per Linux/macOS nel runtime unico.
# Installa Qwen TTS nel runtime/venv già creato da scripts/linux/setup.sh e prova a
# compilare llama.cpp in runtime/llama. Non testato su tutte le distribuzioni.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

PY=""
for candidate in runtime/bin/python3 .venv/bin/python3; do
  if [ -x "$candidate" ]; then PY="$candidate"; break; fi
done
if [ -z "$PY" ]; then
  echo "Runtime assente: esegui prima scripts/linux/setup.sh (RVC)." >&2
  exit 1
fi

echo "== TTS nel runtime base: Qwen3-TTS =="
"$PY" -m pip install transformers==4.57.3 accelerate==1.12.0 einops soxr sox onnxruntime
"$PY" -m pip install --no-deps qwen-tts==0.1.1

echo "== QA LFM: compilazione llama.cpp in runtime/llama =="
mkdir -p runtime/llama
if command -v cmake >/dev/null 2>&1 && command -v git >/dev/null 2>&1; then
  if [ ! -d runtime/llama-src ]; then
    git clone --depth 1 https://github.com/ggml-org/llama.cpp runtime/llama-src
  fi
  cmake -S runtime/llama-src -B runtime/llama-src/build -DLLAMA_CURL=OFF -DGGML_CUDA="${RVC_LLAMA_CUDA:-OFF}"
  cmake --build runtime/llama-src/build -j "$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
  cp -f runtime/llama-src/build/bin/llama-cli runtime/llama/llama-cli
  cp -f runtime/llama-src/build/bin/*.so* runtime/llama/ 2>/dev/null || true
  cp -f runtime/llama-src/build/bin/*.dylib runtime/llama/ 2>/dev/null || true
  chmod +x runtime/llama/llama-cli || true
else
  echo "cmake/git non trovati: LFM QA non disponibile finché non installi llama.cpp in runtime/llama/llama-cli." >&2
fi

echo "TTS sperimentale installato nel runtime base. I modelli Qwen/LFM si scaricano dalla vista Voce."
