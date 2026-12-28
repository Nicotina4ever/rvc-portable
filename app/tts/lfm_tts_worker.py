"""Worker JSONL per LFM3-Audio-2B TTS via llama.cpp (llama-tts.exe).

Stesso protocollo di qwen_worker.py, ma senza torch: invoca il binario
llama-tts del runtime bundlato. Riusa il componente QA lfm3-audio-2b-q8
(GGUF + mmproj): nessun download aggiuntivo. Solo TTS con voci maschile/
femminili; il cloning --tts-speaker-file non è garantito per questo modello
e resta disattivato.

VRAM: di default gira su CPU (-ngl 0) per non contendere memoria GPU ad
altri motori; override con RVC_LFM_NGL (es. "99" per offload completo).
"""

from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time
import traceback
from typing import Any, Dict, List

_PROTOCOL = sys.stdout
try:
    sys.stdout = sys.stderr
except Exception:
    pass

APP_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LANGUAGES = {
    "italian": "it", "italiano": "it",
    "english": "en", "inglese": "en",
    "french": "fr", "francese": "fr",
    "german": "de", "tedesco": "de",
    "spanish": "es", "spagnolo": "es",
    "portuguese": "pt", "portoghese": "pt",
    "japanese": "ja", "giapponese": "ja",
    "korean": "ko", "coreano": "ko",
    "chinese": "zh", "cinese": "zh", "mandarin": "zh",
    "arabic": "ar", "arabo": "ar",
    "hindi": "hi",
    "russian": "ru", "russo": "ru",
}


def _send(payload: Dict[str, Any]) -> None:
    _PROTOCOL.write(json.dumps(payload, ensure_ascii=False) + "\n")
    _PROTOCOL.flush()


def _tts_binary() -> str:
    for name in ("llama-tts.exe", "llama-tts"):
        path = os.path.join(APP_ROOT, "runtime", "llama", name)
        if os.path.isfile(path):
            return path
    raise RuntimeError("Runtime llama-tts mancante (componente llama-runtime-win-x64)")


class LfmTtsWorker:
    def __init__(self) -> None:
        self.binary = ""
        self.gguf = ""
        self.mmproj = ""
        self.variant = ""

    def load(self, model_path: str, variant: str) -> Dict[str, Any]:
        if not model_path or not os.path.isdir(model_path):
            raise RuntimeError("Cartella modello LFM3 non trovata: %s" % model_path)
        ggufs = sorted(glob.glob(os.path.join(model_path, "*.gguf")))
        main = [p for p in ggufs if not os.path.basename(p).lower().startswith("mmproj")]
        mm = [p for p in ggufs if os.path.basename(p).lower().startswith("mmproj")]
        if not main:
            raise RuntimeError("GGUF LFM3 mancante in %s" % model_path)
        self.binary = _tts_binary()
        self.gguf = main[0]
        self.mmproj = mm[0] if mm else ""
        self.variant = variant
        return {
            "loaded": True,
            "variant": variant,
            "model": os.path.basename(self.gguf),
        }

    def unload(self) -> Dict[str, Any]:
        self.gguf = ""
        self.mmproj = ""
        return {"unloaded": True}

    def synthesize(self, request: Dict[str, Any]) -> Dict[str, Any]:
        import soundfile as sf

        if not self.gguf:
            raise RuntimeError("Modello LFM3 non caricato")
        text = str(request.get("text") or "").strip()
        if not text:
            raise RuntimeError("Testo vuoto")
        language_raw = str(request.get("language") or "Italian").strip().lower()
        lang = LANGUAGES.get(language_raw, "it")
        voice = str(request.get("voice") or request.get("speaker") or "female").strip().lower()
        if voice not in ("male", "female"):
            voice = "female"
        ngl = os.environ.get("RVC_LFM_NGL", "").strip() or "0"
        output = str(request.get("output") or "")
        if not output:
            raise RuntimeError("Percorso output mancante")
        os.makedirs(os.path.dirname(output), exist_ok=True)
        cmd: List[str] = [self.binary, "-m", self.gguf]
        if self.mmproj:
            cmd += ["-mm", self.mmproj]
        cmd += ["-p", text, "--tts-lang", lang, "--tts-voice", voice, "-o", output, "-ngl", ngl]
        started = time.time()
        completed = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        )
        if completed.returncode != 0:
            tail = ((completed.stderr or "") + (completed.stdout or ""))[-800:]
            raise RuntimeError("llama-tts fallito (rc=%s): %s" % (completed.returncode, tail.strip()))
        data, sr = sf.read(output, dtype="float32", always_2d=True)
        frames = int(data.shape[0])
        return {
            "output": output,
            "sample_rate": int(sr),
            "seconds": round(time.time() - started, 2),
            "duration_s": round(float(frames) / float(sr), 2),
        }

    def handle(self, request: Dict[str, Any]) -> Dict[str, Any]:
        command = str(request.get("command") or "")
        if command == "load":
            return self.load(str(request.get("model_path") or ""), str(request.get("variant") or ""))
        if command == "synthesize":
            return self.synthesize(request)
        if command == "unload":
            return self.unload()
        if command == "ping":
            return {"pong": True, "variant": self.variant}
        raise RuntimeError("Comando sconosciuto: %s" % command)

    def run(self) -> int:
        _send({"event": "ready", "pid": os.getpid()})
        for raw in sys.stdin:
            raw = raw.strip()
            if not raw:
                continue
            request_id = None
            try:
                request = json.loads(raw)
                request_id = request.get("id")
                if request.get("command") == "shutdown":
                    _send({"id": request_id, "ok": True, "result": {"shutdown": True}})
                    break
                result = self.handle(request)
                _send({"id": request_id, "ok": True, "result": result})
            except Exception as exc:  # noqa: BLE001
                _send({
                    "id": request_id,
                    "ok": False,
                    "error": str(exc),
                    "traceback": traceback.format_exc(limit=4),
                })
        return 0


if __name__ == "__main__":
    raise SystemExit(LfmTtsWorker().run())
