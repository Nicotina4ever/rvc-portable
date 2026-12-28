"""Worker RVC 3.12 persistente (JSONL su stdio), motore RVC WebUI senza fairseq.

Protocollo compatibile con app/core/worker.py: ping/status/load/infer/unload/
cancel/shutdown. stdout e' riservato al protocollo; i print delle librerie
finiscono su stderr.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Duplica stdout per il protocollo e redirige il fd 1 su stderr.
_PROTOCOL_OUT = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n", buffering=1)
os.dup2(2, 1)
sys.stdout = sys.stderr

WORKER_VERSION = 2
DEFAULT_PARAMS = {
    "pitch": 0,
    "method": "rmvpe",
    "index_rate": 0.5,
    "resample_sr": 0,
    "rms_mix_rate": 1.0,
    "protect": 0.33,
    "output_format": "wav",
    "formant": 0,
    "filter_radius": 3,
}


class WorkerError(Exception):
    def __init__(self, code: str, message: str, detail: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail


def send(payload: Dict[str, Any]) -> None:
    _PROTOCOL_OUT.write(json.dumps(payload, ensure_ascii=False) + "\n")
    _PROTOCOL_OUT.flush()


def _result(request_id, data: Dict[str, Any]) -> None:
    send({"ev": "result", "id": request_id, "ok": True, "data": data})


def _error(request_id, code: str, message: str, detail: str = "") -> None:
    payload: Dict[str, Any] = {"ev": "error", "id": request_id, "ok": False, "code": code, "message": message}
    if detail:
        payload["detail"] = detail[-4000:]
    send(payload)


def _tail(text: str, limit: int = 4000) -> str:
    value = str(text or "").strip()
    return value[-limit:] if len(value) > limit else value


def _params(value: Any) -> Dict[str, Any]:
    result = dict(DEFAULT_PARAMS)
    if isinstance(value, dict):
        for key in result:
            if value.get(key) is not None:
                result[key] = value[key]
    try:
        result["pitch"] = int(result["pitch"])
    except (TypeError, ValueError):
        result["pitch"] = 0
    for key in ("index_rate", "rms_mix_rate", "protect"):
        try:
            result[key] = float(result[key])
        except (TypeError, ValueError):
            result[key] = DEFAULT_PARAMS[key]
    for key in ("resample_sr", "formant", "filter_radius"):
        try:
            result[key] = int(result[key])
        except (TypeError, ValueError):
            result[key] = DEFAULT_PARAMS[key]
    method = str(result.get("method") or "rmvpe").strip().lower()
    result["method"] = method if method in ("pm", "rmvpe", "fcpe") else "rmvpe"
    fmt = str(result.get("output_format") or "wav").strip().lower()
    result["output_format"] = fmt if fmt in ("wav", "flac") else "wav"
    return result


class Rvc312Worker:
    def __init__(self, device: str = "auto") -> None:
        self.requested_device = str(device or "auto")
        self.config = None
        self.vc = None
        self.torch = None
        self.device = self.requested_device
        self.loaded = False
        self.model_path = ""
        self.index_path = ""
        self.tgt_sr = 0
        self.started_at = time.time()
        self.infer_count = 0
        self.busy = False

    def _ensure_backend(self) -> None:
        if self.vc is not None:
            return
        send({"ev": "log", "message": "caricamento motore RVC 3.12 (senza fairseq)"})
        from rvc312_assets import ensure_rvc_assets

        assets = ensure_rvc_assets()
        os.environ.setdefault("RVC_HUBERT_PATH", str(assets / "hubert_base"))
        os.environ.setdefault("rmvpe_root", str(assets / "rmvpe"))
        import torch
        from configs.config import Config
        from infer.vc.modules import VC

        self.torch = torch
        original_argv = sys.argv[:]
        sys.argv = [sys.argv[0]]
        try:
            self.config = Config()
        finally:
            sys.argv = original_argv
        self.vc = VC(self.config)
        self.device = str(getattr(self.config, "device", self.device))

    def _status(self) -> Dict[str, Any]:
        return {
            "worker_version": WORKER_VERSION,
            "engine": "rvc312",
            "pid": os.getpid(),
            "python": sys.version.split()[0],
            "torch": str(getattr(self.torch, "__version__", "")),
            "requested_device": self.requested_device,
            "device": self.device,
            "loaded": self.loaded,
            "model": self.model_path,
            "index": self.index_path,
            "tgt_sr": self.tgt_sr,
            "busy": self.busy,
            "infer_count": self.infer_count,
            "uptime_s": round(time.time() - self.started_at, 2),
        }

    def _unload_model(self) -> None:
        if self.vc is not None and self.loaded:
            try:
                self.vc.get_vc("")
            except Exception:
                pass
        self.loaded = False
        self.model_path = ""
        self.index_path = ""
        self.tgt_sr = 0
        try:
            if self.torch is not None and self.torch.cuda.is_available():
                self.torch.cuda.empty_cache()
        except Exception:
            pass

    def op_ping(self, req):
        _result(req.get("id"), {"pong": True, "pid": os.getpid(), "device": self.device, "loaded": self.loaded})

    def op_status(self, req):
        _result(req.get("id"), self._status())

    def op_load(self, req):
        model = str(req.get("model") or "").strip()
        index = str(req.get("index") or "").strip()
        if not model or not os.path.isfile(model):
            raise WorkerError("model_invalid", "modello non trovato: %s" % model)
        if index and not os.path.isfile(index):
            raise WorkerError("index_invalid", "indice non trovato: %s" % index)
        self._ensure_backend()
        os.environ["weight_root"] = str(Path(model).resolve().parent)
        model_name = Path(model).name
        started = time.time()
        try:
            self.vc.get_vc(model_name)
        except Exception as exc:
            raise WorkerError("model_invalid", "impossibile caricare il modello: %s" % exc, _tail(traceback.format_exc())) from exc
        self.loaded = True
        self.model_path = os.path.abspath(model)
        self.index_path = os.path.abspath(index) if index else ""
        self.tgt_sr = int(getattr(self.vc, "tgt_sr", 0) or 0)
        data = self._status()
        data["load_elapsed_s"] = round(time.time() - started, 2)
        _result(req.get("id"), data)

    def op_unload(self, req):
        self._unload_model()
        data = self._status()
        data["unloaded"] = True
        _result(req.get("id"), data)

    def op_infer(self, req):
        request_id = req.get("id")
        started = time.time()
        input_path = str(req.get("input") or "").strip()
        output_path = str(req.get("output") or "").strip()
        params = _params(req.get("params"))
        if not input_path or not os.path.isfile(input_path):
            raise WorkerError("input_missing", "file di input non trovato: %s" % input_path)
        if not output_path:
            raise WorkerError("validation_error", "percorso di output mancante")
        if self.vc is None or not self.loaded:
            raise WorkerError("engine_unavailable", "nessun modello caricato: invia prima 'load'")
        self.busy = True
        try:
            status, result = self.vc.vc_single(
                0, os.path.abspath(input_path), params["pitch"], params["method"],
                self.index_path, params["index_rate"], params["resample_sr"],
                params["rms_mix_rate"], params["protect"],
            )
            if not result or result[0] is None or result[1] is None:
                raise WorkerError("engine_error", "inferenza senza audio: %s" % (status,))
            sample_rate, audio = int(result[0]), result[1]
            import soundfile as sf

            destination = os.path.abspath(output_path)
            os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
            fmt = "FLAC" if params["output_format"] == "flac" else "WAV"
            tmp = destination + ".part-%d" % os.getpid()
            try:
                sf.write(tmp, audio, sample_rate, format=fmt, subtype="PCM_16")
                os.replace(tmp, destination)
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
            frames = int(getattr(audio, "shape", [len(audio)])[0])
            duration_s = round(frames / float(sample_rate), 3) if sample_rate else 0.0
            self.infer_count += 1
            send({
                "ev": "done", "id": request_id, "ok": True, "output": destination,
                "duration_s": duration_s, "sample_rate": sample_rate,
                "elapsed_s": round(time.time() - started, 3), "frames": frames,
            })
        finally:
            self.busy = False

    def handle(self, req: Dict[str, Any]) -> bool:
        if not isinstance(req, dict):
            return True
        op = str(req.get("op") or "")
        rid = req.get("id")
        try:
            if op == "ping":
                self.op_ping(req)
            elif op == "status":
                self.op_status(req)
            elif op == "load":
                self.op_load(req)
            elif op == "infer":
                self.op_infer(req)
            elif op == "unload":
                self.op_unload(req)
            elif op == "cancel":
                _result(rid, {"canceled": True})
            elif op == "shutdown":
                _result(rid, {"shutdown": True})
                return False
            else:
                raise WorkerError("protocol_error", "operazione sconosciuta: %r" % op)
        except WorkerError as exc:
            _error(rid, exc.code, exc.message, exc.detail)
        except Exception as exc:
            _error(rid, "engine_error", "errore interno del worker: %s" % exc, _tail(traceback.format_exc()))
        return True


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(prog="rvc312-worker")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--log-file", default="")
    args = parser.parse_args(argv)
    worker = Rvc312Worker(args.device)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            _error(None, "protocol_error", "JSON non valido")
            continue
        if not worker.handle(request):
            break
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
