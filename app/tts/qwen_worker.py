"""Worker JSONL per Qwen3-TTS, eseguito nel runtime laterale Python 3.12.

Protocollo su stdin/stdout (una richiesta JSON per riga):
  {"id": 1, "command": "load", "model_path": "...", "variant": "..."}
  {"id": 2, "command": "synthesize", "text": "...", ...}
  {"id": 3, "command": "unload"}
  {"id": 4, "command": "shutdown"}
Le risposte sono JSON con ``id``, ``ok`` e ``result``/``error``.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
from typing import Any, Dict

_PROTOCOL = sys.stdout
try:
    sys.stdout = sys.stderr
except Exception:
    pass


def _send(payload: Dict[str, Any]) -> None:
    _PROTOCOL.write(json.dumps(payload, ensure_ascii=False) + "\n")
    _PROTOCOL.flush()


def _pick_device(torch) -> str:
    """CUDA se disponibile e utilizzabile; override con RVC_TTS_DEVICE=cpu."""
    forced = os.environ.get("RVC_TTS_DEVICE", "").strip().lower()
    if forced == "cpu":
        return "cpu"
    if torch.cuda.is_available() and torch.cuda.device_count() > 0:
        return "cuda"
    return "cpu"


class QwenWorker:
    def __init__(self) -> None:
        self.model = None
        self.variant = ""
        self.model_path = ""
        self.device = "cpu"
        self._prompt_cache: Dict[str, Any] = {}

    def load(self, model_path: str, variant: str) -> Dict[str, Any]:
        import torch
        from qwen_tts import Qwen3TTSModel

        if not model_path or not os.path.isdir(model_path):
            raise RuntimeError("Cartella modello Qwen3-TTS non trovata: %s" % model_path)
        self.unload()
        device = _pick_device(torch)
        dtype = torch.bfloat16 if device == "cuda" else torch.float32
        started = time.time()
        self.model = Qwen3TTSModel.from_pretrained(
            model_path,
            device_map="cuda:0" if device == "cuda" else "cpu",
            dtype=dtype,
            attn_implementation="sdpa",
        )
        self.device = device
        self.variant = variant
        self.model_path = model_path
        return {
            "loaded": True,
            "variant": variant,
            "load_seconds": round(time.time() - started, 2),
            "device": device,
        }

    def unload(self) -> Dict[str, Any]:
        self._prompt_cache = {}
        if self.model is not None:
            del self.model
            self.model = None
            try:
                import torch

                if torch.cuda.is_available() and torch.cuda.device_count() > 0:
                    torch.cuda.empty_cache()
            except Exception:
                pass
        return {"unloaded": True}

    def synthesize(self, request: Dict[str, Any]) -> Dict[str, Any]:
        import soundfile as sf
        import torch

        if self.model is None:
            raise RuntimeError("Modello Qwen3-TTS non caricato")
        variant = str(request.get("variant") or self.variant)
        if variant != self.variant:
            raise RuntimeError("Variante richiesta diversa da quella caricata")
        text = str(request.get("text") or "").strip()
        if not text:
            raise RuntimeError("Testo vuoto")
        language = str(request.get("language") or "Italian")
        seed = request.get("seed")
        if seed is not None:
            torch.manual_seed(int(seed))
        started = time.time()
        if "customvoice" in variant:
            speaker = str(request.get("speaker") or "")
            if not speaker:
                raise RuntimeError("Speaker CustomVoice mancante")
            kwargs = {"text": text, "language": language, "speaker": speaker}
            instruct = str(request.get("instruct") or "").strip()
            if instruct:
                kwargs["instruct"] = instruct
            wavs, sr = self.model.generate_custom_voice(**kwargs)
        elif "voicedesign" in variant:
            instruct = str(request.get("instruct") or "").strip()
            if not instruct:
                raise RuntimeError("VoiceDesign richiede una descrizione")
            wavs, sr = self.model.generate_voice_design(text=text, language=language, instruct=instruct)
        else:
            ref_audio = str(request.get("ref_audio") or "")
            ref_text = str(request.get("ref_text") or "").strip()
            if not ref_audio or not os.path.isfile(ref_audio):
                raise RuntimeError("Audio di clonazione mancante")
            key = "%s|%s" % (ref_audio, ref_text)
            prompt = self._prompt_cache.get(key)
            if prompt is None:
                prompt = self.model.create_voice_clone_prompt(
                    ref_audio=ref_audio,
                    ref_text=ref_text or None,
                    x_vector_only_mode=not bool(ref_text),
                )
                self._prompt_cache = {key: prompt}
            wavs, sr = self.model.generate_voice_clone(
                text=text, language=language, voice_clone_prompt=prompt
            )
        output = str(request.get("output") or "")
        if not output:
            raise RuntimeError("Percorso output mancante")
        os.makedirs(os.path.dirname(output), exist_ok=True)
        tmp = output + ".tmp.wav"
        sf.write(tmp, wavs[0], sr)
        os.replace(tmp, output)
        info = {
            "output": output,
            "sample_rate": int(sr),
            "seconds": round(time.time() - started, 2),
            "duration_s": round(len(wavs[0]) / float(sr), 2),
        }
        if self.device == "cuda":
            info["vram_peak_mb"] = round(torch.cuda.max_memory_allocated() / 1048576.0, 1)
        return info

    def handle(self, request: Dict[str, Any]) -> Dict[str, Any]:
        command = str(request.get("command") or "")
        if command == "load":
            return self.load(str(request.get("model_path") or ""), str(request.get("variant") or "qwen3-tts-1.7b-base"))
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
    raise SystemExit(QwenWorker().run())
