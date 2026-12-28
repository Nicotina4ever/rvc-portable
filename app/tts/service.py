"""Servizio TTS: risolve runtime/modello e genera un take raw per un chunk."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

from ..components import ComponentService
from ..core.gpu import GATE
from .audio import compose_project
from .engines import all_capabilities, find_caps
from .profiles import detect_hardware
from .projects import TtsProjectError, TtsProjectStore
from .qa import (
    analyze_voice,
    plan_samples,
    plan_variations,
    plan_workflow,
    qa_available,
    transcribe,
)
from .service_errors import TtsError
from .text import word_error_rate
from .worker_client import TtsWorkerClient
from .worker_errors import WorkerError


def resolve_tts_python(paths, runtime: str = "legacy") -> str:
    env = os.environ.get("RVC_TTS_PYTHON", "").strip()
    if env and os.path.isfile(env):
        return env
    if runtime == "sidecar312":
        for candidate in (
            os.path.join(paths.app_root, "runtime312", "python.exe"),
            os.path.join(paths.app_root, "runtime312", "bin", "python3"),
        ):
            if os.path.isfile(candidate):
                return candidate
        raise TtsError(
            "Runtime sidecar Python 3.12 non installato: serve il componente runtime TTS (runtime312)",
            "tts_runtime_missing",
        )
    candidates = (
        os.path.join(paths.app_root, "runtime", "python.exe"),
        os.path.join(paths.app_root, "runtime", "bin", "python3"),
        os.path.join(paths.app_root, ".venv", "bin", "python3"),
        os.path.join(paths.app_root, "runtime", "tts", "python.exe"),
        os.path.join(paths.app_root, "runtime", "tts", "bin", "python3"),
    )
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    raise TtsError(
        "Runtime TTS non installato: serve il componente runtime TTS (Python 3.11/3.12 con qwen-tts)",
        "tts_runtime_missing",
    )


WORKFLOW_STEPS = {
    "cloni_voce": ["Carica l'audio della voce da clonare e salvalo come riferimento", "Incolla il testo; salva e rileva i chunk", "Genera, controlla con QA ed esporta"],
    "narrazione": ["Incolla il testo completo e salvalo", "Genera i chunk; il rolling context mantiene la continuità", "Controlla con QA, applica RVC ed esporta"],
    "personaggi": ["Scrivi i dialoghi con un personaggio per riga", "Assegna a ogni personaggio una voce CustomVoice", "Genera e controlla con QA"],
    "voce_design": ["Scarica VoiceDesign se manca", "Descrivi la voce che vuoi creare", "Salva la voce nella libreria e usala sul testo"],
    "emozioni": ["Scarica il motore per emozioni/tag se manca", "Segna i chunk che richiedono enfasi o tag", "Genera i chunk e controlla il risultato"],
    "doppiaggio": ["Prepara il testo adattato e carica il riferimento voce", "Genera i chunk e controlla durata/QA", "Applica RVC ed esporta"],
}


class TtsService:
    def __init__(self, paths, settings_manager=None, component_service=None) -> None:
        self.paths = paths
        self.settings_manager = settings_manager
        self.component_service = component_service or ComponentService(paths, getattr(settings_manager, "settings", None))
        self.store = TtsProjectStore(paths)

    def capabilities(self) -> Dict[str, Any]:
        try:
            python = resolve_tts_python(self.paths)
            runtime_ok, runtime_error = True, ""
        except TtsError as exc:
            python, runtime_ok, runtime_error = "", False, exc.message
        try:
            sidecar_python = resolve_tts_python(self.paths, "sidecar312")
            sidecar_ok, sidecar_error = True, ""
        except TtsError as exc:
            sidecar_python, sidecar_ok, sidecar_error = "", False, exc.message
        components = {item["id"]: item for item in self.component_service.list_components()}
        variants = []
        for caps in all_capabilities():
            component = components.get(str(caps.get("component_id") or "")) or {}
            variants.append({
                **caps,
                "model_installed": bool(component.get("installed")),
                "model_status": component.get("status", "missing"),
            })
        return {
            "hardware": detect_hardware(),
            "runtime": {
                "available": runtime_ok, "python": python, "error": runtime_error,
                "sidecar312": {"available": sidecar_ok, "python": sidecar_python, "error": sidecar_error},
            },
            "variants": variants,
            "qa": {"available": qa_available(self.paths)},
            "worker_script": os.environ.get("RVC_TTS_WORKER") or os.path.join(self.paths.app_root, "app", "tts", "qwen_worker.py"),
        }

    def _model_path(self, variant_id: str) -> tuple:
        try:
            caps = find_caps(variant_id)
        except KeyError as exc:
            raise TtsError("Variante TTS sconosciuta: %s" % variant_id, "tts_project_invalid") from exc
        component_id = caps.component_id
        if not component_id:
            raise TtsError("Modello TTS non disponibile nel catalogo: %s" % variant_id, "tts_model_missing")
        component = self.component_service.catalog_component(component_id)
        install_subdir = str(component.get("install_subdir") or "")
        if not install_subdir:
            raise TtsError("Percorso modello mancante nel catalogo", "tts_model_missing")
        path = os.path.join(self.paths.models_cache_dir, *install_subdir.split("/"))
        status = self.component_service.status(component_id)
        if not status.get("installed") or not os.path.isdir(path):
            raise TtsError("Modello TTS non installato: %s" % component.get("title", component_id), "tts_model_missing")
        return path, component_id, str(component.get("version") or "")

    def synthesize(self, project_id: str, chunk_id: str, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        overrides = overrides if isinstance(overrides, dict) else {}
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        tts = project.get("tts") or {}
        variant_id = str(overrides.get("variant_id") or tts.get("variant_id") or "qwen3-tts-1.7b-base")
        try:
            caps = find_caps(variant_id)
        except KeyError as exc:
            raise TtsError("Variante TTS sconosciuta: %s" % variant_id, "tts_project_invalid") from exc
        issues = self.store.validate_settings(project)
        if issues:
            raise TtsError(" ".join(issues), "tts_reference_required")
        if variant_id != (tts.get("variant_id") or ""):
            raise TtsError("La variante del progetto non corrisponde a quella richiesta", "tts_variant_mismatch")
        chunk = next((item for item in project.get("chunks") or [] if item.get("id") == chunk_id), None)
        if chunk is None:
            raise TtsError("Chunk non trovato", "tts_chunk_not_found")
        python = resolve_tts_python(self.paths, caps.runtime)
        model_path, component_id, model_version = self._model_path(variant_id)
        worker_script = os.environ.get("RVC_TTS_WORKER") or os.path.join(self.paths.app_root, "app", "tts", caps.worker)
        if not os.path.isfile(worker_script):
            raise TtsError("Script worker TTS mancante", "tts_worker_missing")
        project_dir = self.store._dir(project_id)
        take_number = len(chunk.get("takes") or []) + 1
        take_id = "t%04d" % take_number
        relative = os.path.join("audio", "%s_%s_raw.wav" % (chunk_id, take_id))
        output = os.path.join(project_dir, relative)
        os.makedirs(os.path.dirname(output), exist_ok=True)
        text = str(chunk.get("tts_text") or chunk.get("text") or "").strip()
        if not text:
            raise TtsError("Il chunk non ha testo", "tts_text_empty")
        instruction = str(overrides.get("instruction") if overrides.get("instruction") is not None else (chunk.get("instruction") or tts.get("instruct") or "")).strip()
        payload: Dict[str, Any] = {
            "variant": variant_id,
            "text": text,
            "language": str(tts.get("language") or "Italian"),
            "seed": int(overrides.get("seed") or chunk.get("seed") or 7),
            "output": output,
        }
        if "customvoice" in variant_id:
            speaker = str(overrides.get("speaker") or tts.get("speaker") or "")
            if not speaker:
                raise TtsError("Scegli una voce CustomVoice", "tts_settings_invalid")
            payload["speaker"] = speaker
            if instruction:
                payload["instruct"] = instruction
        elif "voicedesign" in variant_id:
            payload["instruct"] = instruction
        elif caps.requires_clone_audio or caps.supports_rolling_context:
            ref = tts.get("reference") or {}
            ref_audio = os.path.join(project_dir, str(ref.get("audio") or ""))
            ref_text = str(ref.get("transcript") or "")
            context_source = "reference"
            sample_slot = str(chunk.get("sample_slot") or "")
            sample = (tts.get("samples") or {}).get(sample_slot) or {}
            if sample_slot and sample.get("audio"):
                sample_path = os.path.join(project_dir, str(sample["audio"]))
                if os.path.isfile(sample_path) and str(sample.get("transcript") or "").strip():
                    ref_audio = sample_path
                    ref_text = str(sample["transcript"])
                    context_source = "sample_" + sample_slot
            if context_source == "reference" and bool(tts.get("use_rolling_context")):
                previous = None
                for other in project.get("chunks") or []:
                    if (other.get("order") or 0) < (chunk.get("order") or 0):
                        if previous is None or (other.get("order") or 0) > (previous.get("order") or 0):
                            previous = other
                if previous is not None:
                    prev_take = next((x for x in previous.get("takes") or [] if x.get("id") == previous.get("active_take")), None)
                    if prev_take and prev_take.get("raw_path"):
                        prev_rel = str(prev_take["raw_path"])
                        prev_path = prev_rel if os.path.isabs(prev_rel) else os.path.join(project_dir, prev_rel)
                        duration = float(prev_take.get("duration_s") or 0.0)
                        if os.path.isfile(prev_path) and duration >= 1.0:
                            try:
                                import numpy as np
                                import soundfile as sf
                                data, rate = sf.read(prev_path, dtype="float32", always_2d=True)
                                take_samples = max(1, int(rate * min(2.8, duration * 0.6)))
                                tail = data[-take_samples:]
                                if tail.shape[1] > 1:
                                    tail = tail.mean(axis=1)
                                else:
                                    tail = tail[:, 0]
                                fade = min(len(tail) // 10, int(rate * 0.02))
                                if fade > 0:
                                    tail[:fade] *= np.linspace(0.0, 1.0, fade, dtype="float32")
                                refdir = os.path.join(project_dir, "ref")
                                os.makedirs(refdir, exist_ok=True)
                                tail_path = os.path.join(refdir, "rolling_%s.wav" % previous.get("id"))
                                sf.write(tail_path, tail, rate, subtype="PCM_16")
                                tail_text = ""
                                if qa_available(self.paths):
                                    with GATE.hold("tts rolling transcribe"):
                                        tail_text = transcribe(self.paths, tail_path, language="Italian").get("transcript", "").strip()
                                if tail_text:
                                    ref_audio = tail_path
                                    ref_text = tail_text
                                    context_source = "rolling_tail"
                                else:
                                    prev_text = str(previous.get("tts_text") or previous.get("text") or "").strip()
                                    if prev_text:
                                        ref_audio = prev_path
                                        ref_text = prev_text
                                        context_source = "rolling_prev"
                            except Exception:
                                prev_text = str(previous.get("tts_text") or previous.get("text") or "").strip()
                                if prev_text:
                                    ref_audio = prev_path
                                    ref_text = prev_text
                                    context_source = "rolling_prev"
            payload["ref_audio"] = ref_audio
            payload["ref_text"] = ref_text
            if not ref_audio or not os.path.isfile(ref_audio):
                context_source = "none"
            payload["context_source"] = context_source
        if caps.engine_id == "lfm3-audio":
            payload["voice"] = str(overrides.get("voice") or tts.get("voice") or "female").strip().lower()
        client = TtsWorkerClient(
            python,
            worker_script,
            models_dir=self.paths.models_cache_dir,
            tmp_dir=self.paths.tmp_dir,
            logs_dir=self.paths.logs_dir,
        )
        try:
            with GATE.hold("tts synthesizer"):
                client.start(timeout=60.0)
                client.load(model_path, variant_id, timeout=900.0)
                result = client.synthesize(payload, timeout=1800.0)
        except WorkerError as exc:
            raise TtsError(exc.message, exc.code) from exc
        finally:
            client.close()
        take = {
            "id": take_id,
            "created_at": time.time(),
            "raw_path": relative.replace("\\", "/"),
            "rvc_path": "",
            "engine_id": caps.engine_id,
            "variant_id": variant_id,
            "model_component": component_id,
            "model_version": model_version,
            "sample_rate": int(result.get("sample_rate") or 0),
            "duration_s": float(result.get("duration_s") or 0.0),
            "seconds": float(result.get("seconds") or 0.0),
            "text": text,
            "instruction": instruction,
            "seed": payload["seed"],
            "label": str(overrides.get("label") or ""),
            "feedback": str(overrides.get("feedback") or ""),
            "context_source": payload.get("context_source", ""),
            "status": "generated",
            "qa": None,
        }
        chunk.setdefault("takes", []).append(take)
        if not overrides.get("keep_active"):
            chunk["active_take"] = take_id
            chunk["status"] = "generated"
        chunk["error"] = ""
        project = self.store._save(project)
        return {"project": project, "take": take}

    def convert_rvc(self, project_id: str, chunk_id: str, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Converte il take raw del chunk col modello RVC configurato nel progetto."""
        overrides = overrides if isinstance(overrides, dict) else {}
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        chunk = next((item for item in project.get("chunks") or [] if item.get("id") == chunk_id), None)
        if chunk is None:
            raise TtsError("Chunk non trovato", "tts_chunk_not_found")
        take = None
        for item in chunk.get("takes") or []:
            if item.get("id") == chunk.get("active_take"):
                take = item
                break
        if take is None:
            raise TtsError("Genera prima il chunk", "tts_take_missing")
        project_dir = self.store._dir(project_id)
        raw_rel = str(take.get("raw_path") or "")
        raw_path = raw_rel if os.path.isabs(raw_rel) else os.path.join(project_dir, raw_rel)
        if not os.path.isfile(raw_path):
            raise TtsError("File raw del chunk mancante", "tts_take_missing")
        rvc = project.get("rvc") or {}
        params = dict(rvc.get("params") or {})
        params.update(overrides.get("params") if isinstance(overrides.get("params"), dict) else {})
        model = str(overrides.get("model_path") or rvc.get("model_path") or "").strip()
        index = str(overrides.get("index_path") or rvc.get("index_path") or "").strip()
        if model and not os.path.isabs(model):
            model = os.path.join(self.paths.app_root, model)
        if index and not os.path.isabs(index):
            index = os.path.join(self.paths.app_root, index)
        if not model or not os.path.isfile(model):
            raise TtsError("Scegli un modello RVC valido per il progetto", "tts_rvc_model_missing")
        python = os.path.join(self.paths.app_root, "runtime", "python.exe")
        if not os.path.isfile(python):
            python = os.path.join(self.paths.app_root, "runtime", "bin", "python3")
        if not os.path.isfile(python):
            python = sys.executable
        helper = os.environ.get("RVC_RVC_HELPER") or os.path.join(self.paths.app_root, "tools", "reaper_helper.py")
        out_dir = os.path.join(project_dir, "audio")
        suffix = "_%s_rvc" % take.get("id", "t")
        command = [
            python, "-B", helper,
            "--input", raw_path, "--output-dir", out_dir,
            "--model", model,
            "--pitch", str(int(params.get("pitch", 0))),
            "--method", str(params.get("method") or "rmvpe"),
            "--protect", str(float(params.get("protect", 0.33))),
            "--index-rate", str(float(params.get("index_rate", 0.3))),
            "--formant", str(int(params.get("formant", 0))),
            "--suffix", suffix,
        ]
        if index and os.path.isfile(index):
            command += ["--index", index]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        with GATE.hold("tts rvc"):
            completed = subprocess.run(
                command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=1800, creationflags=creationflags,
            )
        payload = None
        for line in (completed.stdout or "").splitlines():
            if line.startswith("RESULT "):
                try:
                    payload = json.loads(line[len("RESULT "):])
                except ValueError:
                    payload = None
        if not payload or not payload.get("ok") or not os.path.isfile(str(payload.get("output") or "")):
            detail = (payload or {}).get("error") or (completed.stderr or "").strip()[-300:] or "conversione RVC fallita"
            raise TtsError("RVC: %s" % detail, "tts_rvc_failed")
        final_rel = "audio/%s_%s_rvc.wav" % (chunk_id, take.get("id", "t"))
        final_path = os.path.join(project_dir, final_rel)
        shutil.copy2(payload["output"], final_path)
        take["rvc_path"] = final_rel
        take["rvc_params"] = {
            "model": os.path.basename(model), "index": os.path.basename(index) if index else "",
            "params": params,
        }
        take["rvc_sample_rate"] = int(payload.get("sample_rate") or 0)
        take["status"] = "rvc"
        chunk["status"] = "converted"
        project = self.store._save(project)
        return {"project": project, "take": take}

    def qa_chunk(self, project_id: str, chunk_id: str) -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        chunk = next((item for item in project.get("chunks") or [] if item.get("id") == chunk_id), None)
        if chunk is None:
            raise TtsError("Chunk non trovato", "tts_chunk_not_found")
        take = None
        for item in chunk.get("takes") or []:
            if item.get("id") == chunk.get("active_take"):
                take = item
                break
        if take is None:
            raise TtsError("Genera prima il chunk", "tts_take_missing")
        project_dir = self.store._dir(project_id)
        raw_rel = str(take.get("raw_path") or "")
        raw_path = raw_rel if os.path.isabs(raw_rel) else os.path.join(project_dir, raw_rel)
        with GATE.hold("tts qa"):
            result = transcribe(self.paths, raw_path, language="Italian")
        reference = str(chunk.get("tts_text") or chunk.get("text") or "")
        metrics = word_error_rate(reference, result["transcript"])
        qa = {
            "transcript": result["transcript"],
            "wer": metrics["wer"],
            "errors": metrics["errors"],
            "ops": metrics["ops"],
            "seconds": result["seconds"],
            "model": result["model"],
            "checked_at": time.time(),
            "flagged": metrics["wer"] > 0.12,
        }
        take["qa"] = qa
        chunk["qa"] = qa
        chunk["status"] = "qa_flag" if qa["flagged"] else chunk.get("status", "generated")
        project = self.store._save(project)
        return {"project": project, "take": take, "qa": qa}

    def export_project(self, project_id: str, lane: str = "final", allow_raw: bool = False) -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        project_dir = self.store._dir(project_id)
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", str(project.get("name") or "export")).strip("-") or "export"
        destination = os.path.join(project_dir, "exports", safe_name + ".wav")
        result = compose_project(project, project_dir, lane="final" if lane != "raw" else "raw", destination=destination)
        if lane != "raw" and not allow_raw and (result["missing"] or result["raw_fallback"]):
            try:
                os.remove(destination)
            except OSError:
                pass
            raise TtsError(
                "Export non completo: %d chunk mancanti, %d ancora raw. Converti tutti i chunk con RVC."
                % (len(result["missing"]), len(result["raw_fallback"])),
                "tts_export_incomplete",
            )
        result["export_path"] = destination
        result["filename"] = os.path.basename(destination)
        return result

    def cleanup_project(self, project_id: str) -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        project_dir = self.store._dir(project_id)
        keep = set()
        trimmed = []
        freed = 0
        for chunk in project.get("chunks") or []:
            active = None
            for take in chunk.get("takes") or []:
                if take.get("id") == chunk.get("active_take"):
                    active = take
                    break
            if active is not None:
                for key in ("raw_path", "rvc_path"):
                    rel = str(active.get(key) or "")
                    if rel:
                        keep.add(os.path.normpath(rel))
                trimmed_chunk = dict(chunk)
                trimmed_chunk["takes"] = [active]
                trimmed.append(trimmed_chunk)
            else:
                trimmed.append(chunk)
        audio_dir = os.path.join(project_dir, "audio")
        if os.path.isdir(audio_dir):
            for base, _dirs, names in os.walk(audio_dir):
                for name in names:
                    full = os.path.join(base, name)
                    rel = os.path.relpath(full, project_dir)
                    if os.path.normpath(rel) not in keep:
                        try:
                            freed += os.path.getsize(full)
                            os.remove(full)
                        except OSError:
                            pass
        preview_dir = os.path.join(project_dir, "preview")
        if os.path.isdir(preview_dir):
            import shutil

            freed += sum(
                os.path.getsize(os.path.join(base, name))
                for base, _dirs, names in os.walk(preview_dir)
                for name in names
            )
            shutil.rmtree(preview_dir, ignore_errors=True)
        exports_dir = os.path.join(project_dir, "exports")
        if os.path.isdir(exports_dir):
            import shutil

            freed += sum(
                os.path.getsize(os.path.join(base, name))
                for base, _dirs, names in os.walk(exports_dir)
                for name in names
            )
            shutil.rmtree(exports_dir, ignore_errors=True)
        project["chunks"] = trimmed
        self.store._save(project)
        return {"project": project, "freed_bytes": freed}

    def suggest_voice(self, project_id: str, audio_path: str = "") -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        tts = project.setdefault("tts", {})
        if "customvoice" not in str(tts.get("variant_id") or ""):
            raise TtsError("La scelta automatica della voce vale per CustomVoice", "tts_speaker_unavailable")
        target = str(audio_path or (project.get("rvc") or {}).get("target_audio") or "").strip()
        if not target or not os.path.isfile(target):
            raise TtsError("Scegli un audio della voce target per far ascoltare LFM", "tts_target_audio_missing")
        target_dir = os.path.join(self.store._dir(project_id), "target")
        os.makedirs(target_dir, exist_ok=True)
        clip = os.path.join(target_dir, "target_clip.wav")
        try:
            import soundfile as sf

            data, rate = sf.read(target, dtype="float32", always_2d=True)
            data = data[: int(rate * 8.0)]
            mono = data.mean(axis=1) if data.ndim > 1 else data
            sf.write(clip, mono, int(rate), subtype="PCM_16")
        except Exception as exc:
            raise TtsError("Audio target non leggibile per LFM: %s" % exc, "tts_target_audio_missing") from exc
        with GATE.hold("tts voice analysis"):
            analysis = analyze_voice(self.paths, clip)
        if not analysis.get("speaker"):
            raise TtsError("LFM non ha riconosciuto il sesso della voce: scegli lo speaker a mano", "tts_voice_unclear")
        tts["speaker"] = analysis["speaker"]
        tts["speaker_source"] = "lfm"
        project.setdefault("rvc", {})["target_audio"] = target
        project = self.store._save(project)
        return {"project": project, "suggestion": analysis}

    def reference_from_target(self, project_id: str, transcript: str = "") -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        rvc = project.get("rvc") or {}
        target = str(rvc.get("target_audio") or "").strip()
        if not target or not os.path.isfile(target):
            raise TtsError("Scegli prima un audio della voce target nel modello RVC", "tts_target_audio_missing")
        text = str(transcript or "").strip()
        if not text:
            if not qa_available(self.paths):
                raise TtsError("LFM non installato: scrivi la trascrizione a mano", "tts_qa_missing")
            with GATE.hold("tts reference transcribe"):
                result = transcribe(self.paths, target, language="Italian")
            text = str(result.get("transcript") or "").strip()
            if not text:
                raise TtsError("Trascrizione LFM vuota", "tts_qa_failed")
        project = self.store.set_reference(project_id, target, text)
        return {"project": project, "transcript": text, "issues": self.store.validate_settings(project)}

    def convert_all(self, project_id: str) -> Dict[str, Any]:
        """Genera i chunk mancanti e converte tutto il progetto con RVC."""
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        converted = skipped = 0
        failed = []
        for chunk in list(project.get("chunks") or []):
            cid = chunk.get("id")
            take = next((x for x in chunk.get("takes") or [] if x.get("id") == chunk.get("active_take")), None)
            try:
                if take and take.get("rvc_path"):
                    skipped += 1
                    continue
                if not take or not take.get("raw_path"):
                    syn = self.synthesize(project_id, cid)
                    project = syn["project"]
                conv = self.convert_rvc(project_id, cid)
                project = conv["project"]
                converted += 1
            except TtsError as exc:
                failed.append({"chunk": cid, "error": exc.message})
        try:
            project = self.store.get(project_id)
        except TtsProjectError:
            pass
        return {"project": project, "converted": converted, "skipped": skipped, "failed": failed}

    def send_to_android(self, project_id: str, lane: str = "final") -> Dict[str, Any]:
        settings = getattr(self.settings_manager, "settings", None)
        android = getattr(settings, "android", None)
        if android is None or not getattr(android, "enabled", False) or not getattr(android, "shared_dir", ""):
            raise TtsError("Ponte Android non configurato: attiva la cartella Dropbox in Impostazioni", "tts_android_unavailable")
        result = self.export_project(project_id, "final" if lane != "raw" else "raw")
        from ..android_bridge import shared_paths

        paths = shared_paths(android.shared_dir, android)
        out_dir = paths.get("output_dir") or ""
        if not out_dir:
            raise TtsError("Cartella AudioOut Android non configurata", "tts_android_unavailable")
        try:
            os.makedirs(out_dir, exist_ok=True)
            destination = os.path.join(out_dir, result["filename"])
            tmp = destination + ".tmp"
            shutil.copy2(result["export_path"], tmp)
            os.replace(tmp, destination)
        except OSError as exc:
            raise TtsError("Copia in Dropbox/AudioOut non riuscita: %s" % exc, "tts_android_write_failed") from exc
        return {"path": destination, "filename": result["filename"], "duration_s": result["duration_s"], "lane": lane}

    def select_take(self, project_id: str, chunk_id: str, take_id: str) -> Dict[str, Any]:
        project = self.store.get(project_id)
        chunk = next((item for item in project.get("chunks") or [] if item.get("id") == chunk_id), None)
        if chunk is None:
            raise TtsError("Chunk non trovato", "tts_chunk_not_found")
        take = next((item for item in chunk.get("takes") or [] if item.get("id") == take_id), None)
        if take is None:
            raise TtsError("Take non trovato", "tts_take_missing")
        chunk["active_take"] = take_id
        chunk["status"] = "converted" if take.get("rvc_path") else ("qa_flag" if (take.get("qa") or {}).get("flagged") else "generated")
        chunk["qa"] = take.get("qa")
        return {"project": self.store._save(project), "take": take}

    @staticmethod
    def _guide(state: Dict[str, Any], feedback: str, scope: str, chunk_ids: List[str], count: int) -> Dict[str, Any]:
        """Sceglie i chunk da rigenerare e traduce il feedback in indicazioni."""
        text = " ".join(str(feedback or "").lower().split())
        chunks = list(state.get("chunks") or [])
        selected = [cid for cid in (chunk_ids or []) if any(c.get("id") == cid for c in chunks)]
        words = [w.strip(".,;:!?()\"'") for w in text.split() if len(w.strip(".,;:!?()\"'")) >= 4]
        matches = []
        for chunk in chunks:
            body = str(chunk.get("text") or "").lower()
            if any(w in body for w in words):
                matches.append(chunk.get("id"))
        flagged = [c.get("id") for c in chunks if (c.get("qa") or {}).get("flagged") or c.get("status") == "qa_flag"]
        reason = ""
        if scope == "selected":
            targets = selected or matches
            reason = "chunk selezionato"
        elif scope == "flagged":
            targets = flagged
            reason = "chunk segnalati dal QA"
        elif scope == "all":
            targets = [c.get("id") for c in chunks]
            reason = "tutti i chunk richiesti"
        else:
            if matches and len(matches) < len(chunks):
                targets = matches
                reason = "parole del feedback trovate in %d chunk" % len(matches)
            elif flagged:
                targets = flagged
                reason = "nessun testo del feedback corrisponde: uso i chunk segnalati dal QA"
            else:
                targets = [c.get("id") for c in chunks]
                reason = "nessuna indicazione specifica: rigenero tutto"
        hints = []
        if any(k in text for k in ("lent", "frett", "veloc", "paus", "ritmo")):
            hints.append("parla più lentamente e allunga le pause sulla punteggiatura")
        if any(k in text for k in ("pronunc", "articol", "biascic", "lingua")):
            hints.append("articola meglio le parole e rendi la pronuncia più chiara")
        if any(k in text for k in ("tono", "fredd", "piat", "cald", "espress", "emozion")):
            hints.append("usa un tono più caldo, naturale ed espressivo")
        if any(k in text for k in ("volume", "bass", "forte", "volume")):
            hints.append("mantieni un volume costante e una dizione uniforme")
        if any(k in text for k in ("tronc", "salt", "mang", "fine", "interromp")):
            hints.append("non troncare la fine delle frasi e rispetta le pause")
        if not hints and text:
            hints.append("segui con precisione questa indicazione: " + feedback.strip())
        styles = [
            "più lenta e con pause più marcate",
            "tono più caldo e vicino, ritmo naturale",
            "dizione più netta e ritmo più deciso",
            "più espressiva, con variazioni di intonazione",
        ]
        return {"chunks": targets, "reason": reason, "hints": hints, "instruction": "", "source": "regole",
                "styles": styles[: max(2, min(4, count))]}

    def generate_variations(self, project_id: str, feedback: str = "", scope: str = "auto",
                            chunk_ids: Optional[List[str]] = None, count: int = 2) -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        count = max(2, min(4, int(count or 2)))
        guide = self._guide(project, feedback, str(scope or "auto"), list(chunk_ids or []), count)
        chunks_all = list(project.get("chunks") or [])
        if str(feedback or "").strip() and qa_available(self.paths):
            try:
                with GATE.hold("tts guide plan"):
                    plan = plan_variations(self.paths, chunks_all, feedback, str(scope or "auto"))
            except Exception:
                plan = None
            if plan:
                planned = []
                for index in plan.get("indices") or []:
                    if 1 <= index <= len(chunks_all):
                        cid = chunks_all[index - 1].get("id")
                        if cid and cid not in planned:
                            planned.append(cid)
                if str(scope or "auto") == "all":
                    planned = [c.get("id") for c in chunks_all]
                elif str(scope or "auto") == "flagged":
                    allowed = set(guide["chunks"])
                    planned = [cid for cid in planned if cid in allowed] or list(guide["chunks"])
                elif str(scope or "auto") == "selected":
                    allowed = set(guide["chunks"])
                    planned = [cid for cid in planned if cid in allowed] or list(guide["chunks"])
                if planned:
                    guide["chunks"] = planned
                    guide["reason"] = plan.get("reason") or "scelto da LFM"
                    if plan.get("instruction"):
                        guide["instruction"] = plan["instruction"]
                        guide["hints"] = [plan["instruction"]]
                    if plan.get("engine"):
                        known = {item["variant_id"] for item in all_capabilities()}
                        if plan["engine"] in known:
                            guide["suggested_engine"] = plan["engine"]
                    guide["source"] = "lfm"
        by_id = {c.get("id"): c for c in chunks_all}
        locked = [cid for cid in guide["chunks"] if (by_id.get(cid) or {}).get("locked")]
        if locked:
            guide["chunks"] = [cid for cid in guide["chunks"] if cid not in locked]
            guide["locked"] = locked
        if not guide["chunks"]:
            raise TtsError("I chunk scelti sono bloccati: sbloccali per rigenerare", "tts_chunks_locked")
        generated = []
        failed = []
        letters = "ABCD"
        base_instruction = str(feedback or "").strip()
        for cid in guide["chunks"]:
            chunk = next((c for c in project.get("chunks") or [] if c.get("id") == cid), None)
            if chunk is None:
                continue
            base_seed = int(chunk.get("seed") or 7)
            old_instruction = str(chunk.get("instruction") or "")
            for index in range(count):
                label = letters[index] if index < len(letters) else str(index + 1)
                style = guide["styles"][index % len(guide["styles"])]
                parts = [old_instruction] if old_instruction else []
                if guide["hints"]:
                    parts.append("Correzione richiesta: " + "; ".join(guide["hints"]) + ".")
                elif guide.get("instruction"):
                    parts.append("Indicazione: " + str(guide["instruction"]) + ".")
                parts.append("Variante %s: %s." % (label, style))
                instruction = " ".join(p for p in parts if p)
                try:
                    result = self.synthesize(project_id, cid, {
                        "instruction": instruction, "seed": base_seed + 31 * (index + 1),
                        "label": label, "feedback": base_instruction, "keep_active": True,
                    })
                    generated.append({"chunk_id": cid, "take_id": result["take"]["id"], "label": label,
                                      "seed": result["take"]["seed"], "duration_s": result["take"]["duration_s"]})
                    project = result["project"]
                except TtsError as exc:
                    failed.append({"chunk_id": cid, "label": label, "error": exc.message})
        try:
            project = self.store.get(project_id)
        except TtsProjectError:
            pass
        return {"project": project, "guide": guide, "generated": generated, "failed": failed, "count": count}

    def set_sample(self, project_id: str, slot: str, audio_path: str, transcript: str = "") -> Dict[str, Any]:
        slot = str(slot or "").strip().lower()
        if slot not in ("neutral", "energetic", "light"):
            raise TtsError("Slot sample non valido", "tts_sample_invalid")
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        source = str(audio_path or "").strip()
        if not source or not os.path.isfile(source):
            raise TtsError("Scegli un file audio per il sample", "tts_sample_missing")
        text = str(transcript or "").strip()
        if not text:
            if not qa_available(self.paths):
                raise TtsError("LFM non disponibile: scrivi la trascrizione del sample", "tts_qa_missing")
            with GATE.hold("tts sample transcribe"):
                text = transcribe(self.paths, source, language="Italian").get("transcript", "").strip()
            if not text:
                raise TtsError("Trascrizione LFM vuota", "tts_qa_failed")
        folder = os.path.join(self.store._dir(project_id), "samples")
        os.makedirs(folder, exist_ok=True)
        ext = os.path.splitext(source)[1].lower() or ".wav"
        target = os.path.join(folder, slot + ext)
        shutil.copy2(source, target)
        tts = project.setdefault("tts", {})
        samples = tts.setdefault("samples", {})
        samples[slot] = {"audio": "samples/" + slot + ext, "transcript": text}
        project = self.store._save(project)
        return {"project": project, "sample": samples[slot], "slot": slot}

    def assign_samples(self, project_id: str) -> Dict[str, Any]:
        try:
            project = self.store.get(project_id)
        except TtsProjectError as exc:
            raise TtsError(exc.message, exc.code) from exc
        samples = (project.get("tts") or {}).get("samples") or {}
        if not samples:
            raise TtsError("Salva prima almeno un sample del kit voce", "tts_sample_missing")
        if not qa_available(self.paths):
            raise TtsError("LFM non installato", "tts_qa_missing")
        with GATE.hold("tts sample plan"):
            plan = plan_samples(self.paths, project.get("chunks") or [])
        if not plan:
            raise TtsError("LFM non ha restituito un piano sample valido", "tts_qa_failed")
        reason = plan.get("reason") or ""
        for number, chunk in enumerate(project.get("chunks") or [], start=1):
            slot = (plan.get("assignments") or {}).get(number)
            if slot in samples:
                chunk["sample_slot"] = slot
        project = self.store._save(project)
        return {"project": project, "assignments": plan.get("assignments") or {}, "reason": reason}

    def recommend_workflow(self, goal: str) -> Dict[str, Any]:
        goal = str(goal or "").strip()
        if not goal:
            raise TtsError("Scrivi cosa vuoi realizzare", "tts_workflow_goal_missing")
        hw = detect_hardware()
        profile = str(hw.get("profile") or "B")
        variants = [item for item in all_capabilities() if item.get("downloadable", True)]
        allowed = {item["variant_id"]: item for item in variants}
        labels = {item["variant_id"]: item.get("label") or item["variant_id"] for item in variants}
        plan = None
        if qa_available(self.paths):
            with GATE.hold("tts workflow plan"):
                plan = plan_workflow(self.paths, goal, profile, variants)
        source = "lfm"
        if not plan or plan.get("engine") not in allowed:
            source = "regole"
            low = goal.lower()
            if any(w in low for w in ("personagg", "dialog", "voci diverse", "due voci", "piu voci")):
                plan = {"workflow": "personaggi", "engine": "qwen3-tts-1.7b-customvoice", "reason": "Servono voci diverse per i personaggi.", "steps": ["Scrivi il copione", "Assegna una voce a ogni personaggio", "Genera e controlla con QA"]}
            elif any(w in low for w in ("descriv", "inventa una voce", "crea una voce", "voce nuova")):
                plan = {"workflow": "voce_design", "engine": "qwen3-tts-1.7b-voicedesign", "reason": "La voce va creata da una descrizione.", "steps": ["Scarica VoiceDesign", "Descrivi la voce", "Salva il risultato"]}
            elif any(w in low for w in ("emozion", "risat", "sospir", "tag", "urlo")):
                engine = "chatterbox-multilingual" if profile == "A" else "qwen3-tts-1.7b-customvoice"
                plan = {"workflow": "emozioni", "engine": engine, "reason": "Servono tag/emozioni: Chatterbox Multilingual sul profilo A, istruzioni CustomVoice sul profilo B.", "steps": ["Scarica il motore se manca", "Scrivi i testi", "Genera i chunk emozionali"]}
            elif any(w in low for w in ("clona", "mia voce", "clonare", "voce da un audio")):
                plan = {"workflow": "cloni_voce", "engine": "qwen3-tts-1.7b-base", "reason": "Bisogna clonare una voce da un riferimento audio.", "steps": ["Carica un audio di riferimento", "Salvalo nel progetto", "Genera il testo"]}
            elif any(w in low for w in ("doppi", "tradu", "adatta")):
                plan = {"workflow": "doppiaggio", "engine": "qwen3-tts-1.7b-base", "reason": "Serve un doppiaggio con voce clonata.", "steps": ["Prepara il testo adattato", "Carica il riferimento voce", "Genera e controlla la durata"]}
            else:
                plan = {"workflow": "narrazione", "engine": "qwen3-tts-1.7b-base", "reason": "Testo lungo con voce continua.", "steps": ["Incolla il testo completo", "Salva e rileva i chunk", "Genera, QA ed esporta"]}
        item = allowed[plan["engine"]]
        status = self.component_service.status(item["component_id"])
        return {
            "goal": goal, "profile": profile, "hardware": hw, "source": source,
            "workflow": plan.get("workflow"), "engine": plan["engine"], "engine_label": labels.get(plan["engine"], plan["engine"]),
            "reason": plan.get("reason") or "", "steps": WORKFLOW_STEPS.get(plan.get("workflow"), plan.get("steps") or []),
            "component_id": item["component_id"], "installed": bool(status.get("installed")),
        }
