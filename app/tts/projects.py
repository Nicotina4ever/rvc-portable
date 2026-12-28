"""Progetti TTS persistenti: script, riferimento di clonazione, chunk e take."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import uuid
from typing import Any, Dict, List

from .engines import find_caps
from .profiles import detect_profile, rvc_defaults
from .text import split_script

SCHEMA_VERSION = 1
PROJECT_ID_RE = re.compile(r"^[a-f0-9]{8,32}$")


class TtsProjectError(RuntimeError):
    def __init__(self, message: str, code: str = "tts_project_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class TtsProjectStore:
    def __init__(self, paths) -> None:
        self.paths = paths
        self.root = os.path.join(paths.data_dir, "tts", "projects")
        os.makedirs(self.root, exist_ok=True)

    def _dir(self, project_id: str) -> str:
        if not PROJECT_ID_RE.match(str(project_id or "")):
            raise TtsProjectError("Progetto TTS non valido", "tts_project_not_found")
        return os.path.join(self.root, project_id)

    def _normalize_tts(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """Allinea engine_id e rolling context alla variante risolta."""
        tts = project.get("tts")
        if not isinstance(tts, dict):
            return project
        variant_id = str(tts.get("variant_id") or "")
        if not variant_id:
            return project
        try:
            caps = find_caps(variant_id)
        except KeyError:
            return project
        tts["engine_id"] = caps.engine_id
        if not caps.supports_rolling_context:
            tts["use_rolling_context"] = False
        return project

    def _save(self, project: Dict[str, Any]) -> Dict[str, Any]:
        self._normalize_tts(project)
        directory = self._dir(project["id"])
        os.makedirs(directory, exist_ok=True)
        project["updated_at"] = time.time()
        target = os.path.join(directory, "project.json")
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(project, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp, target)
        return project

    def list(self) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for name in sorted(os.listdir(self.root)):
            path = os.path.join(self.root, name, "project.json")
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    project = json.load(handle)
                items.append(
                    {
                        "id": project.get("id", name),
                        "name": project.get("name", ""),
                        "updated_at": project.get("updated_at", 0),
                        "chunks": len(project.get("chunks") or []),
                        "schema_version": project.get("schema_version", 1),
                    }
                )
            except (OSError, ValueError):
                continue
        items.sort(key=lambda item: item.get("updated_at") or 0, reverse=True)
        return items

    def get(self, project_id: str) -> Dict[str, Any]:
        path = os.path.join(self._dir(project_id), "project.json")
        if not os.path.isfile(path):
            raise TtsProjectError("Progetto TTS non trovato", "tts_project_not_found")
        with open(path, "r", encoding="utf-8") as handle:
            project = json.load(handle)
        if int(project.get("schema_version") or 1) > SCHEMA_VERSION:
            raise TtsProjectError(
                "Progetto creato da una versione piu' recente; aggiorna RVC Portable",
                "tts_schema_newer",
            )
        return project

    def create(
        self,
        name: str,
        script: str,
        *,
        language: str = "it",
        variant_id: str = "qwen3-tts-1.7b-base",
        rvc_model: str = "",
        rvc_index: str = "",
        gap_ms: int = 300,
        output_sr: int = 48000,
    ) -> Dict[str, Any]:
        caps = find_caps(variant_id)
        project_id = uuid.uuid4().hex[:12]
        project = {
            "schema_version": SCHEMA_VERSION,
            "id": project_id,
            "name": str(name or "").strip() or "Progetto TTS",
            "language": language or "it",
            "script": str(script or ""),
            "tts": {
                "engine_id": caps.engine_id,
                "variant_id": caps.variant_id,
                "speaker": caps.speakers[0] if caps.speakers else "",
                "language": "Italian",
                "instruct": "",
                "voice": "female" if caps.engine_id == "lfm3-audio" else "",
                "use_rolling_context": bool(caps.supports_rolling_context),
                "reference": {"audio": "", "transcript": "", "sha256": ""},
            },
            "rvc": {
                "model_path": rvc_model or "",
                "index_path": rvc_index or "",
                "params": rvc_defaults(detect_profile()),
            },
            "gap_ms": max(0, min(5000, int(gap_ms))),
            "output_sr": int(output_sr or 48000),
            "chunks": [],
            "created_at": time.time(),
            "updated_at": time.time(),
        }
        return self._save(project)

    def split(self, project_id: str, max_chars: int = 180) -> Dict[str, Any]:
        project = self.get(project_id)
        texts = split_script(project.get("script") or "", max_chars=max_chars)
        existing = {chunk.get("text"): chunk for chunk in project.get("chunks") or []}
        chunks = []
        for index, text in enumerate(texts):
            previous = existing.get(text)
            if previous and previous.get("order") == index:
                chunks.append(previous)
                continue
            chunks.append(
                {
                    "id": "c%04d" % (index + 1),
                    "order": index,
                    "text": text,
                    "tts_text": text,
                    "instruction": "",
                    "status": "missing",
                    "error": "",
                    "seed": 0,
                    "takes": [],
                    "active_take": None,
                    "locked": False,
                }
            )
        project["chunks"] = chunks
        return self._save(project)

    def add_chunk(self, project_id: str, after_chunk_id: str = "", text: str = "x") -> Dict[str, Any]:
        project = self.get(project_id)
        chunks = sorted(project.get("chunks") or [], key=lambda c: c.get("order") or 0)
        used = {c.get("id") for c in chunks}
        number = 1
        while ("c%04d" % number) in used:
            number += 1
        new_chunk = {
            "id": "c%04d" % number, "order": len(chunks), "text": str(text or "..." ),
            "tts_text": "", "instruction": "", "status": "missing", "error": "",
            "seed": 0, "takes": [], "active_take": None, "locked": False,
        }
        position = len(chunks)
        if after_chunk_id:
            for index, chunk in enumerate(chunks):
                if chunk.get("id") == after_chunk_id:
                    position = index + 1
                    break
        chunks.insert(position, new_chunk)
        for index, chunk in enumerate(chunks):
            chunk["order"] = index
        project["chunks"] = chunks
        project["script"] = " ".join(str(c.get("text") or "") for c in chunks).strip()
        return self._save(project)

    def merge_chunk_next(self, project_id: str, chunk_id: str) -> Dict[str, Any]:
        project = self.get(project_id)
        chunks = sorted(project.get("chunks") or [], key=lambda c: c.get("order") or 0)
        index = next((i for i, c in enumerate(chunks) if c.get("id") == chunk_id), None)
        if index is None or index + 1 >= len(chunks):
            raise TtsProjectError("Nessun chunk successivo da unire", "tts_chunk_not_found")
        first, second = chunks[index], chunks[index + 1]
        joined = (str(first.get("text") or "").rstrip() + " " + str(second.get("text") or "").lstrip()).strip()
        tts_joined = (str(first.get("tts_text") or "").rstrip() + " " + str(second.get("tts_text") or "").lstrip()).strip()
        first["text"] = joined
        first["tts_text"] = tts_joined
        first["takes"] = []
        first["active_take"] = None
        first["status"] = "missing"
        first["qa"] = None
        chunks.pop(index + 1)
        for n, chunk in enumerate(chunks):
            chunk["order"] = n
        project["chunks"] = chunks
        project["script"] = " ".join(str(c.get("text") or "") for c in chunks).strip()
        return self._save(project)

    def update_chunk(self, project_id: str, chunk_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
        project = self.get(project_id)
        for chunk in project.get("chunks") or []:
            if chunk.get("id") == chunk_id:
                for key in ("text", "tts_text", "instruction", "seed", "locked"):
                    if key in fields:
                        chunk[key] = fields[key]
                return self._save(project)
        raise TtsProjectError("Chunk non trovato", "tts_chunk_not_found")

    def set_reference(self, project_id: str, source_audio: str, transcript: str) -> Dict[str, Any]:
        project = self.get(project_id)
        if not source_audio or not os.path.isfile(source_audio):
            raise TtsProjectError("Audio di clonazione non trovato", "tts_reference_missing")
        with open(source_audio, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        target_dir = os.path.join(self._dir(project_id), "ref")
        os.makedirs(target_dir, exist_ok=True)
        ext = os.path.splitext(source_audio)[1].lower() or ".wav"
        target = os.path.join(target_dir, "voice_ref" + ext)
        shutil.copy2(source_audio, target)
        project.setdefault("tts", {})["reference"] = {
            "audio": os.path.join("ref", "voice_ref" + ext),
            "transcript": str(transcript or "").strip(),
            "sha256": digest,
        }
        return self._save(project)

    def validate_settings(self, project: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        tts = project.get("tts") or {}
        try:
            caps = find_caps(str(tts.get("variant_id") or ""))
        except KeyError:
            return ["Variante TTS sconosciuta: %s" % (tts.get("variant_id") or "")]
        ref = tts.get("reference") or {}
        if caps.requires_clone_audio and not ref.get("audio"):
            errors.append("%s richiede un audio di clonazione (3-15 s, sola voce)." % caps.label)
        elif caps.requires_clone_audio and not os.path.isfile(os.path.join(self._dir(project.get("id") or ""), str(ref.get("audio") or ""))):
            errors.append("File audio di clonazione mancante nel progetto.")
        if caps.requires_ref_text and not str(ref.get("transcript") or "").strip():
            errors.append("Serve la trascrizione esatta dell'audio di clonazione.")
        if caps.engine_id == "audio8" and ref.get("audio") and not str(ref.get("transcript") or "").strip():
            errors.append("Audio8: se scegli un audio di clonazione serve anche la trascrizione esatta.")
        if caps.supports_instruct and caps.speakers and str(tts.get("speaker") or "") not in caps.speakers:
            errors.append("Voce CustomVoice non valida.")
        if caps.requires_instruction:
            has_chunk = any(str(item.get("instruction") or "").strip() for item in project.get("chunks") or [])
            if not has_chunk and not str(tts.get("instruct") or "").strip():
                errors.append("VoiceDesign richiede una descrizione di voce o stile.")
        return errors

    def delete(self, project_id: str) -> bool:
        directory = self._dir(project_id)
        if not os.path.isdir(directory):
            return False
        shutil.rmtree(directory)
        return True
