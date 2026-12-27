"""Coda TTS persistente: un solo worker, job su disco in data/tts/jobs.json."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from .service import TtsError, TtsService


def _summary(kind: str, result: Any) -> Dict[str, Any]:
    if not isinstance(result, dict):
        return {}
    if kind == "convert_all":
        return {"converted": result.get("converted", 0), "skipped": result.get("skipped", 0),
                "failed": result.get("failed", [])}
    if kind in ("synthesize", "convert"):
        take = result.get("take") or {}
        return {"take_id": take.get("id"), "duration_s": take.get("duration_s"), "status": take.get("status")}
    if kind == "qa":
        qa = result.get("qa") or {}
        return {"wer": qa.get("wer"), "transcript": qa.get("transcript"), "flagged": qa.get("flagged")}
    if kind == "export":
        return {"export_path": result.get("export_path"), "duration_s": result.get("duration_s")}
    if kind == "variations":
        return {"guide": result.get("guide"), "generated": result.get("generated", []), "failed": result.get("failed", []), "count": result.get("count")}
    return {}


class TtsJobManager:
    def __init__(self, paths, settings_manager=None, component_service=None) -> None:
        self.paths = paths
        self.settings_manager = settings_manager
        self.component_service = component_service
        self.dir = os.path.join(paths.data_dir, "tts")
        self.path_file = os.path.join(self.dir, "jobs.json")
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._jobs: List[Dict[str, Any]] = []
        self._thread: Optional[threading.Thread] = None
        self._stop = False
        self._load()

    # ---------------------------------------------------------------- storage
    def _load(self) -> None:
        try:
            with open(self.path_file, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, list):
                self._jobs = data[:40]
        except (OSError, ValueError):
            self._jobs = []
        for job in self._jobs:
            if job.get("status") in ("queued", "running"):
                job["status"] = "error"
                job["error"] = {"code": "tts_job_interrupted", "message": "Job interrotto da un riavvio"}

    def _persist(self) -> None:
        os.makedirs(self.dir, exist_ok=True)
        tmp = self.path_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(self._jobs[:40], handle, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path_file)

    def _ensure_thread(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop = False
        self._thread = threading.Thread(target=self._loop, name="tts-jobs", daemon=True)
        self._thread.start()

    # -------------------------------------------------------------------- api
    def create(self, kind: str, project_id: str, chunk_id: str = "", payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        kind = str(kind or "").strip().lower()
        if kind not in ("synthesize", "convert", "convert_all", "qa", "export", "variations"):
            raise TtsError("Tipo job TTS non valido", "tts_job_invalid")
        if not project_id:
            raise TtsError("Progetto mancante", "tts_job_invalid")
        with self._cond:
            for job in self._jobs:
                if (job.get("kind") == kind and job.get("project_id") == project_id
                        and job.get("chunk_id") == (chunk_id or "")
                        and job.get("status") in ("queued", "running")):
                    return dict(job)
            job = {
                "id": uuid.uuid4().hex[:12], "kind": kind, "project_id": project_id,
                "chunk_id": chunk_id or "", "payload": payload or {},
                "status": "queued", "progress": 0.0, "message": "In coda",
                "created_at": time.time(), "started_at": None, "finished_at": None,
                "result": {}, "error": None,
            }
            self._jobs.insert(0, job)
            self._persist()
            self._ensure_thread()
            self._cond.notify_all()
            return dict(job)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for job in self._jobs:
                if job.get("id") == job_id:
                    return dict(job)
        return None

    def list(self, project_id: str = "", limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            jobs = [dict(j) for j in self._jobs if not project_id or j.get("project_id") == project_id]
        return jobs[:limit]

    # ----------------------------------------------------------------- worker
    def _loop(self) -> None:
        while True:
            with self._cond:
                while not self._stop:
                    queued = [j for j in self._jobs if j.get("status") == "queued"]
                    if queued:
                        job = queued[-1]
                        job["status"] = "running"
                        job["started_at"] = time.time()
                        job["progress"] = 1.0
                        job["message"] = "In esecuzione"
                        self._persist()
                        break
                    self._cond.wait(timeout=2.0)
                else:
                    return
            try:
                result = self._execute(job)
                with self._lock:
                    job["status"] = "done"
                    job["progress"] = 100.0
                    job["message"] = "Completato"
                    job["result"] = _summary(job["kind"], result)
            except TtsError as exc:
                with self._lock:
                    job["status"] = "error"
                    job["message"] = exc.message
                    job["error"] = {"code": exc.code, "message": exc.message}
            except Exception as exc:  # pragma: no cover - errore imprevisto
                with self._lock:
                    job["status"] = "error"
                    job["message"] = str(exc)
                    job["error"] = {"code": "tts_job_failed", "message": str(exc)}
            finally:
                with self._lock:
                    job["finished_at"] = time.time()
                    self._persist()

    def _execute(self, job: Dict[str, Any]) -> Any:
        service = TtsService(self.paths, self.settings_manager, self.component_service)
        kind = job["kind"]
        project_id = job["project_id"]
        chunk_id = job.get("chunk_id") or ""
        payload = job.get("payload") or {}
        if kind == "synthesize":
            return service.synthesize(project_id, chunk_id, payload)
        if kind == "convert":
            return service.convert_rvc(project_id, chunk_id, payload)
        if kind == "convert_all":
            return service.convert_all(project_id)
        if kind == "qa":
            return service.qa_chunk(project_id, chunk_id)
        if kind == "variations":
            return service.generate_variations(
                project_id, str(payload.get("feedback") or ""), str(payload.get("scope") or "auto"),
                list(payload.get("chunk_ids") or []), int(payload.get("count") or 2))
        return service.export_project(project_id, str(payload.get("lane") or "final"), bool(payload.get("allow_raw")))
