"""Installa/aggiorna Qwen3-TTS nel runtime Python 3.9 di RVC Portable (Windows).

Eseguito da setup.bat dopo il download del runtime e dei pesi training.
Rende il runtime unico capace di RVC + Qwen; su Linux/macOS usare setup-tts.sh.
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import time

PYTORCH_INDEX = "https://download.pytorch.org/whl/cu121"


def _has_qwen() -> bool:
    try:
        import torch
        import torchvision
        from qwen_tts import Qwen3TTSModel  # noqa: F401
        return torch.__version__.startswith("2.2.2") and torchvision.__version__.startswith("0.17.2")
    except Exception:
        return False


def _clean_pip_residues() -> None:
    import glob
    import site

    for root in site.getsitepackages():
        for path in glob.glob(os.path.join(root, "~orch*")):
            shutil.rmtree(path, ignore_errors=True)


def _pip(*args: str) -> None:
    command = [sys.executable, "-m", "pip", "install", *args]
    print("> " + " ".join(command[-6:]), flush=True)
    last = None
    for attempt in range(1, 4):
        _clean_pip_residues()
        try:
            subprocess.run(command, check=True)
            return
        except subprocess.CalledProcessError as exc:
            last = exc
            print("pip tentativo %d fallito, riprovo..." % attempt, flush=True)
            time.sleep(2)
    raise last if last is not None else RuntimeError("pip non riuscito")


def patch_qwen() -> None:
    """Compatibilità qwen_tts con Python 3.9: annotazioni posticipate e config_class."""
    import site

    roots = [p for p in site.getsitepackages() if os.path.isdir(os.path.join(p, "qwen_tts"))]
    changed = 0
    for root in roots:
        for base, _dirs, files in os.walk(os.path.join(root, "qwen_tts")):
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(base, name)
                with open(path, "r", encoding="utf-8") as handle:
                    text = handle.read()
                if "from __future__ import annotations" not in text:
                    with open(path, "w", encoding="utf-8", newline="\n") as handle:
                        handle.write("from __future__ import annotations\n" + text)
                    changed += 1
        tokenizer = os.path.join(root, "qwen_tts", "inference", "qwen3_tts_tokenizer.py")
        if os.path.isfile(tokenizer):
            with open(tokenizer, "r", encoding="utf-8") as handle:
                text = handle.read()
            if "Qwen3TTSTokenizerV1Model.config_class =" not in text:
                text = text.replace(
                    '        AutoConfig.register("qwen3_tts_tokenizer_25hz", Qwen3TTSTokenizerV1Config)\n',
                    '        Qwen3TTSTokenizerV1Model.config_class = Qwen3TTSTokenizerV1Config\n'
                    '        Qwen3TTSTokenizerV2Model.config_class = Qwen3TTSTokenizerV2Config\n'
                    '        AutoConfig.register("qwen3_tts_tokenizer_25hz", Qwen3TTSTokenizerV1Config)\n',
                )
                with open(tokenizer, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
    print("qwen_tts: patch Python 3.9 applicata (%d file)" % changed, flush=True)


def main() -> int:
    if os.name != "nt":
        print("Questo script è per Windows/Python 3.9; su Linux/macOS usa setup-tts.sh.")
        return 0
    if _has_qwen():
        patch_qwen()
        print("Qwen TTS già installato nel runtime: niente da fare.")
        return 0
    print("Installazione Qwen TTS nel runtime unico (torch 2.2.2+cu121)...", flush=True)
    _pip("torch==2.2.2+cu121", "torchaudio==2.2.2+cu121", "torchvision==0.17.2+cu121",
         "--index-url", PYTORCH_INDEX, "--no-deps")
    _pip("transformers==4.57.3", "accelerate==1.10.1", "einops", "soxr", "sox", "onnxruntime")
    _pip("--no-deps", "qwen-tts==0.1.1")
    patch_qwen()
    importlib.invalidate_caches()
    print("Qwen TTS installato. Riavvia l'app; i modelli Qwen/LFM si scaricano dalla vista Voce.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
