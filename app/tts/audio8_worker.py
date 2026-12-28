"""Worker JSONL per Audio8 Realistic-Air 0.6B (sidecar runtime Python 3.12).

Stesso protocollo di qwen_worker.py. Modello via AutoModel/AutoProcessor con
trust_remote_code (arktts), codec interno a 44.1 kHz. Il pattern di
generazione replica il test validato (data/tmp/audio8_it_test.py):
processor -> generate(return_dict_in_generate=True) -> decode_audio(codes).
La clonazione usa reference_audio + reference_text del processor (il路径 è
accettato dal processor via soundfile); senza riferimento il modello genera
solo dal testo.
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


def _pick_device(torch):
    """CUDA se disponibile e utilizzabile; override con RVC_TTS_DEVICE=cpu."""
    forced = os.environ.get("RVC_TTS_DEVICE", "").strip().lower()
    if forced == "cpu":
        return torch.device("cpu")
    if torch.cuda.is_available() and torch.cuda.device_count() > 0:
        return torch.device("cuda")
    return torch.device("cpu")


class Audio8Worker:
    def __init__(self) -> None:
        self.model = None
        self.processor = None
        self.variant = ""
        self.model_path = ""
        self.device = None

    def load(self, model_path: str, variant: str) -> Dict[str, Any]:
        import torch
        from transformers import AutoModel, AutoProcessor

        if not model_path or not os.path.isdir(model_path):
            raise RuntimeError("Cartella modello Audio8 non trovata: %s" % model_path)
        self.unload()
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        device = _pick_device(torch)
        dtype = torch.bfloat16 if device.type == "cuda" else torch.float32
        started = time.time()
        # Path locale: nessuna chiamata di rete anche a cache pronta.
        self.processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True)
        self.model = AutoModel.from_pretrained(model_path, trust_remote_code=True, dtype=dtype)
        self.model = self.model.eval().to(device)
        self.device = device
        self.variant = variant
        self.model_path = model_path
        return {
            "loaded": True,
            "variant": variant,
            "load_seconds": round(time.time() - started, 2),
            "device": str(device),
            "sample_rate": int(self.model.config.codec_sample_rate),
        }

    def unload(self) -> Dict[str, Any]:
        self.model = None
        self.processor = None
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

        if self.model is None or self.processor is None:
            raise RuntimeError("Modello Audio8 non caricato")
        text = str(request.get("text") or "").strip()
        if not text:
            raise RuntimeError("Testo vuoto")
        seed = int(request.get("seed") if request.get("seed") is not None else 7)
        device = self.device
        torch.manual_seed(seed)
        generator = torch.Generator(device=device).manual_seed(seed)
        proc_kwargs: Dict[str, Any] = {"text": [text], "return_tensors": "pt"}
        cloned = False
        ref_audio = str(request.get("ref_audio") or "").strip()
        ref_text = str(request.get("ref_text") or "").strip()
        if ref_audio and os.path.isfile(ref_audio) and ref_text:
            proc_kwargs["reference_audio"] = [ref_audio]
            proc_kwargs["reference_text"] = [ref_text]
            cloned = True
        started = time.time()
        inputs = self.processor(**proc_kwargs)
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=int(request.get("max_new_tokens") or 1024),
                temperature=float(request.get("temperature") or 0.8),
                top_p=float(request.get("top_p") or 0.95),
                top_k=int(request.get("top_k") or 50),
                do_sample=True,
                return_dict_in_generate=True,
                generator=generator,
            )
            waveforms, lengths = self.model.decode_audio(output.codes)
        audio = waveforms[0, : int(lengths[0])].float().cpu().numpy()
        sr = int(self.model.config.codec_sample_rate)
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
            "cloned": cloned,
        }
        if device is not None and device.type == "cuda":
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
    raise SystemExit(Audio8Worker().run())
