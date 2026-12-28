"""Worker JSONL per Chatterbox Multilingual TTS (sidecar runtime Python 3.12).

Stesso protocollo di qwen_worker.py. Modello via ChatterboxMultilingualTTS
.from_local sulla cartella del componente (ve.pt, t3_23lang.safetensors,
s3gen.pt, mtl_tokenizer.json, conds.pt). Dipendenze: overlay permanente in
runtime312/cbdeps (override con RVC_CHATTERBOX_DEPS). transformers>=4.5x
rifiuta output_attentions con sdpa: allineare a eager prima della costruzione
di T3, come nel test di riferimento (data/tmp/chatterbox_it_test.py).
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

APP_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LANGUAGES = {
    "italian": "it", "italiano": "it",
    "english": "en", "inglese": "en",
    "french": "fr", "francese": "fr",
    "german": "de", "tedesco": "de",
    "spanish": "es", "spagnolo": "es",
    "portuguese": "pt", "portoghese": "pt",
    "russian": "ru", "russo": "ru",
    "arabic": "ar", "arabo": "ar",
    "hindi": "hi",
    "chinese": "zh", "cinese": "zh", "mandarin": "zh",
    "japanese": "ja", "giapponese": "ja",
    "korean": "ko", "coreano": "ko",
    "polish": "pl", "polacco": "pl",
    "turkish": "tr", "turco": "tr",
    "dutch": "nl", "olandese": "nl",
    "czech": "cs", "ceco": "cs",
}


def _send(payload: Dict[str, Any]) -> None:
    _PROTOCOL.write(json.dumps(payload, ensure_ascii=False) + "\n")
    _PROTOCOL.flush()


def _pick_device(torch):
    """CUDA se disponibile e utilizzabile; override con RVC_TTS_DEVICE=cpu."""
    forced = os.environ.get("RVC_TTS_DEVICE", "").strip().lower()
    if forced == "cpu":
        return torch.device("cpu")
    if torch.cuda.is_available() and torch.cuda.device_count() > 0:
        return torch.device("cuda")
    return torch.device("cpu")


class ChatterboxWorker:
    def __init__(self) -> None:
        self.tts = None
        self.variant = ""
        self.device = None

    def load(self, model_path: str, variant: str) -> Dict[str, Any]:
        import torch

        if not model_path or not os.path.isdir(model_path):
            raise RuntimeError("Cartella modello Chatterbox non trovata: %s" % model_path)
        overlay = os.environ.get("RVC_CHATTERBOX_DEPS", "").strip() or os.path.join(APP_ROOT, "runtime312", "cbdeps")
        if os.path.isdir(overlay):
            sys.path.insert(0, overlay)
        os.environ.setdefault("HF_HUB_OFFLINE", "1")

        # Patch eager prima della costruzione di T3 (vedi test di riferimento).
        from chatterbox.models.t3.llama_configs import LLAMA_CONFIGS

        cfg = LLAMA_CONFIGS.get("Llama_520M")
        if isinstance(cfg, dict):
            cfg["attn_implementation"] = "eager"
        else:
            for config in LLAMA_CONFIGS.values():
                if isinstance(config, dict):
                    config["attn_implementation"] = "eager"

        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        device = _pick_device(torch)
        started = time.time()
        # from_local usa torch.load senza map_location: i pesi sono salvati per CUDA,
        # quindi su CPU la deserializzazione fallirebbe. Mappiamo al device scelto.
        original_load = torch.load

        def _load_with_device(*args, **kwargs):
            kwargs.setdefault("map_location", device)
            return original_load(*args, **kwargs)

        torch.load = _load_with_device
        try:
            self.tts = ChatterboxMultilingualTTS.from_local(model_path, device)
        finally:
            torch.load = original_load
        self.device = device
        self.variant = variant
        return {
            "loaded": True,
            "variant": variant,
            "load_seconds": round(time.time() - started, 2),
            "device": str(device),
            "sample_rate": int(self.tts.sr),
            "languages": sorted(self.tts.get_supported_languages().keys()),
        }

    def unload(self) -> Dict[str, Any]:
        self.tts = None
        self.device = None
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        return {"unloaded": True}

    def synthesize(self, request: Dict[str, Any]) -> Dict[str, Any]:
        import soundfile as sf
        import torch

        if self.tts is None:
            raise RuntimeError("Modello Chatterbox non caricato")
        text = str(request.get("text") or "").strip()
        if not text:
            raise RuntimeError("Testo vuoto")
        language_raw = str(request.get("language") or "Italian").strip().lower()
        lang = LANGUAGES.get(language_raw)
        if lang is None and len(language_raw) == 2:
            lang = language_raw
        if lang is None:
            raise RuntimeError("Lingua non mappata per Chatterbox: %s" % language_raw)
        supported = self.tts.get_supported_languages()
        if lang not in supported:
            raise RuntimeError("Lingua non supportata da Chatterbox: %s" % lang)

        seed = int(request.get("seed") if request.get("seed") is not None else 7)
        torch.manual_seed(seed)

        gen_kwargs: Dict[str, Any] = {"language_id": lang}
        ref_audio = str(request.get("ref_audio") or "").strip()
        if ref_audio and os.path.isfile(ref_audio):
            gen_kwargs["audio_prompt_path"] = ref_audio
        for key in ("exaggeration", "cfg_weight", "temperature", "repetition_penalty", "min_p", "top_p"):
            if key in request and request[key] is not None:
                gen_kwargs[key] = float(request[key])

        started = time.time()
        with torch.inference_mode():
            wav = self.tts.generate(text, **gen_kwargs)
        audio = wav.squeeze().detach().cpu().numpy()
        sr = int(self.tts.sr)
        output_path = str(request.get("output") or "")
        if not output_path:
            raise RuntimeError("Percorso output mancante")
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        tmp = output_path + ".tmp.wav"
        sf.write(tmp, audio, sr, subtype="PCM_16")
        os.replace(tmp, output_path)
        info = {
            "output": output_path,
            "sample_rate": sr,
            "seconds": round(time.time() - started, 2),
            "duration_s": round(float(audio.shape[-1]) / sr, 2),
        }
        if self.device is not None and self.device.type == "cuda":
            info["vram_peak_mb"] = round(torch.cuda.max_memory_allocated() / 1048576.0, 1)
        return info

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
    raise SystemExit(ChatterboxWorker().run())
