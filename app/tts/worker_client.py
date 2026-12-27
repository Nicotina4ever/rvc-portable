"""Client JSONL per il worker Qwen3-TTS, con cache e temporanei nel progetto."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from typing import Any, Dict, Optional

from .worker_errors import WorkerError


class TtsWorkerClient:
    def __init__(
        self,
        python: str,
        worker_script: str,
        *,
        models_dir: str,
        tmp_dir: str,
        logs_dir: str,
        device: str = "0",
    ) -> None:
        self.python = python
        self.worker_script = worker_script
        self.models_dir = models_dir
        self.tmp_dir = tmp_dir
        self.logs_dir = logs_dir
        self.device = str(device or "0")
        self.proc: Optional[subprocess.Popen] = None
        self._lines: "queue.Queue[Optional[str]]" = queue.Queue()
        self._next_id = 0
        self._reader: Optional[threading.Thread] = None
        self._log_handle = None

    def _env(self) -> Dict[str, str]:
        env = os.environ.copy()
        env["HF_HOME"] = os.path.join(self.models_dir, ".hf")
        env["HF_HUB_CACHE"] = os.path.join(self.models_dir, ".hf", "hub")
        env["TRANSFORMERS_CACHE"] = os.path.join(self.models_dir, ".hf", "transformers")
        env["TORCH_HOME"] = os.path.join(self.models_dir, ".torch")
        env["XDG_CACHE_HOME"] = os.path.join(self.models_dir, ".cache")
        env["TMP"] = os.path.join(self.tmp_dir, "tts")
        env["TEMP"] = os.path.join(self.tmp_dir, "tts")
        env["HF_HUB_DISABLE_TELEMETRY"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["CUDA_VISIBLE_DEVICES"] = self.device
        return env

    def start(self, timeout: float = 30.0) -> None:
        if self.proc is not None and self.proc.poll() is None:
            return
        os.makedirs(os.path.join(self.tmp_dir, "tts"), exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)
        self._log_handle = open(os.path.join(self.logs_dir, "tts-worker.log"), "a", encoding="utf-8")
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self._lines = queue.Queue()
        self.proc = subprocess.Popen(
            [self.python, "-B", self.worker_script],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._log_handle,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=self._env(),
            creationflags=creationflags,
        )
        self._reader = threading.Thread(target=self._read_loop, name="tts-worker-reader", daemon=True)
        self._reader.start()
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                line = self._lines.get(timeout=0.5)
            except queue.Empty:
                if self.proc.poll() is not None:
                    raise WorkerError("Worker TTS terminato prima di pronto", "tts_worker_crashed")
                continue
            if line is None:
                raise WorkerError("Worker TTS terminato prima di pronto", "tts_worker_crashed")
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if message.get("event") == "ready":
                return
        raise WorkerError("Timeout avvio worker TTS", "tts_worker_timeout")

    def _read_loop(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        try:
            for line in self.proc.stdout:
                self._lines.put(line.rstrip("\n"))
        finally:
            self._lines.put(None)

    def request(self, payload: Dict[str, Any], timeout: float = 1200.0, on_event=None) -> Any:
        self.start()
        assert self.proc is not None and self.proc.stdin is not None
        self._next_id += 1
        request_id = self._next_id
        body = dict(payload)
        body["id"] = request_id
        try:
            self.proc.stdin.write(json.dumps(body, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except OSError as exc:
            raise WorkerError("Invio al worker TTS fallito: %s" % exc, "tts_worker_crashed") from exc
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                line = self._lines.get(timeout=0.5)
            except queue.Empty:
                if self.proc.poll() is not None:
                    raise WorkerError("Worker TTS terminato", "tts_worker_crashed")
                continue
            if line is None:
                raise WorkerError("Worker TTS terminato", "tts_worker_crashed")
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if "event" in message:
                if on_event:
                    on_event(message)
                continue
            if message.get("id") != request_id:
                continue
            if not message.get("ok"):
                raise WorkerError(str(message.get("error") or "Errore worker TTS"), "tts_worker_error")
            return message.get("result")
        raise WorkerError("Timeout richiesta worker TTS", "tts_worker_timeout")

    def load(self, model_path: str, variant: str, timeout: float = 600.0) -> Any:
        return self.request({"command": "load", "model_path": model_path, "variant": variant}, timeout=timeout)

    def synthesize(self, payload: Dict[str, Any], timeout: float = 1200.0, on_event=None) -> Any:
        body = dict(payload)
        body["command"] = "synthesize"
        return self.request(body, timeout=timeout, on_event=on_event)

    def unload(self, timeout: float = 120.0) -> Any:
        return self.request({"command": "unload"}, timeout=timeout)

    def close(self) -> None:
        proc = self.proc
        if proc is None:
            return
        try:
            if proc.poll() is None:
                self.request({"command": "shutdown"}, timeout=10.0)
        except Exception:
            pass
        try:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=5.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        self.proc = None
        if self._log_handle is not None:
            try:
                self._log_handle.close()
            except Exception:
                pass
            self._log_handle = None
