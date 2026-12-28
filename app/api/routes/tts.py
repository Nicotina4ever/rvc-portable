"""Rotte TTS: capacità, preparatore prompt, progetti e riferimento."""

from __future__ import annotations

import os

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from ...tts.audio import compose_project
from ...tts.engines import ADAPTERS, capabilities_list, find_caps
from ...tts.jobs import TtsJobManager
from ...tts.projects import TtsProjectError, TtsProjectStore
from ...tts.prompt import prepare_prompt
from ...tts.qa import transcribe
from ...tts.service import TtsError, TtsService
from .. import deps
from ..errors import ApiError

router = APIRouter(tags=["tts"])

_STATUS = {
    "tts_project_not_found": 404,
    "tts_chunk_not_found": 404,
    "tts_project_invalid": 422,
    "tts_reference_missing": 422,
    "tts_schema_newer": 409,
    "tts_runtime_missing": 503,
    "tts_model_missing": 422,
    "tts_reference_required": 422,
    "tts_worker_missing": 500,
    "tts_worker_timeout": 504,
    "tts_worker_crashed": 502,
    "tts_worker_error": 500,
    "tts_rvc_model_missing": 422,
    "tts_take_missing": 422,
    "tts_rvc_failed": 500,
    "tts_speaker_unavailable": 422,
    "tts_target_audio_missing": 422,
    "tts_voice_unclear": 422,
    "tts_sample_invalid": 422,
    "tts_sample_missing": 422,
    "tts_workflow_goal_missing": 422,
    "tts_qa_missing": 503,
    "tts_qa_failed": 500,
    "tts_qa_timeout": 504,
    "tts_audio_missing": 422,
    "tts_export_incomplete": 409,
    "tts_job_invalid": 422,
    "tts_chunks_locked": 409,
    "tts_android_unavailable": 422,
    "tts_android_write_failed": 500,
}


def _store(request: Request) -> TtsProjectStore:
    return TtsProjectStore(deps.paths(request))


def _raise(exc: TtsProjectError):
    raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 400))


@router.get("/api/tts/capabilities")
def tts_capabilities():
    return {"engines": [{"id": adapter.id, "variants": capabilities_list(adapter.id)} for adapter in ADAPTERS.values()]}


@router.post("/api/tts/prompt/prepare")
async def tts_prompt_prepare(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise ApiError("tts_project_invalid", "Corpo JSON non valido")
    try:
        result = prepare_prompt(
            str(body.get("intent") or ""),
            str(body.get("variant_id") or "qwen3-tts-1.7b-customvoice"),
            str(body.get("language") or "Italian"),
            str(body.get("text") or ""),
            bool(body.get("strip_tags")),
        )
    except KeyError as exc:
        raise ApiError("tts_project_invalid", str(exc), 422) from exc
    return result


@router.get("/api/tts/projects")
def tts_projects(request: Request):
    return {"projects": _store(request).list()}


@router.post("/api/tts/projects")
async def tts_project_create(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise ApiError("tts_project_invalid", "Corpo JSON non valido", 422)
    store = _store(request)
    try:
        project = store.create(
            str(body.get("name") or "Progetto TTS"),
            str(body.get("script") or ""),
            variant_id=str(body.get("variant_id") or "qwen3-tts-1.7b-base"),
            rvc_model=str(body.get("rvc_model") or ""),
            rvc_index=str(body.get("rvc_index") or ""),
            gap_ms=int(body.get("gap_ms") or 300),
        )
        if body.get("split", True):
            project = store.split(project["id"])
    except TtsProjectError as exc:
        _raise(exc)
    except (KeyError, ValueError) as exc:
        raise ApiError("tts_project_invalid", str(exc), 422) from exc
    return {"project": project}


@router.get("/api/tts/projects/{project_id}")
def tts_project_get(project_id: str, request: Request):
    store = _store(request)
    try:
        project = store.get(project_id)
    except TtsProjectError as exc:
        _raise(exc)
    return {"project": project, "issues": store.validate_settings(project)}


@router.patch("/api/tts/projects/{project_id}")
async def tts_project_patch(project_id: str, request: Request):
    store = _store(request)
    try:
        project = store.get(project_id)
    except TtsProjectError as exc:
        _raise(exc)
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise ApiError("tts_project_invalid", "Corpo JSON non valido", 422)
    for key in ("name", "script", "gap_ms", "output_sr"):
        if key in body:
            project[key] = body[key]
    for key in ("tts", "rvc"):
        if isinstance(body.get(key), dict):
            current = dict(project.get(key) or {})
            if key == "tts" and isinstance(body[key].get("reference"), dict):
                ref = dict(current.get("reference") or {})
                ref.update(body[key]["reference"])
                merged = dict(body[key])
                merged["reference"] = ref
                current.update(merged)
            elif key == "rvc" and isinstance(body[key].get("params"), dict):
                params = dict(current.get("params") or {})
                params.update(body[key]["params"])
                merged = dict(body[key])
                merged["params"] = params
                current.update(merged)
            else:
                current.update(body[key])
            project[key] = current
    if isinstance(body.get("tts"), dict) and body["tts"].get("variant_id"):
        try:
            caps = find_caps(str(project["tts"].get("variant_id") or ""))
            project["tts"]["engine_id"] = caps.engine_id
            project["tts"]["use_rolling_context"] = bool(caps.supports_rolling_context)
            if caps.engine_id == "lfm3-audio" and not project["tts"].get("voice"):
                project["tts"]["voice"] = "female"
        except KeyError:
            pass
    try:
        project = store._save(project)
    except TtsProjectError as exc:
        _raise(exc)
    if body.get("split"):
        try:
            project = store.split(project_id)
        except TtsProjectError as exc:
            _raise(exc)
    return {"project": project, "issues": store.validate_settings(project)}


@router.delete("/api/tts/projects/{project_id}")
def tts_project_delete(project_id: str, request: Request):
    store = _store(request)
    try:
        removed = store.delete(project_id)
    except TtsProjectError as exc:
        _raise(exc)
    if not removed:
        raise ApiError("tts_project_not_found", "Progetto TTS non trovato", 404)
    return {"deleted": True}


@router.post("/api/tts/projects/{project_id}/split")
async def tts_project_split(project_id: str, request: Request):
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    store = _store(request)
    try:
        project = store.split(project_id, max_chars=int((body or {}).get("max_chars") or 180))
    except TtsProjectError as exc:
        _raise(exc)
    return {"project": project}


@router.post("/api/tts/projects/{project_id}/reference")
async def tts_project_reference(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    store = _store(request)
    try:
        project = store.set_reference(
            project_id,
            str((body or {}).get("audio") or ""),
            str((body or {}).get("transcript") or ""),
        )
    except TtsProjectError as exc:
        _raise(exc)
    return {"project": project, "issues": store.validate_settings(project)}


@router.patch("/api/tts/projects/{project_id}/chunks/{chunk_id}")
async def tts_chunk_patch(project_id: str, chunk_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise ApiError("tts_project_invalid", "Corpo JSON non valido", 422)
    store = _store(request)
    try:
        project = store.update_chunk(project_id, chunk_id, body)
    except TtsProjectError as exc:
        _raise(exc)
    return {"project": project}


@router.get("/api/tts/projects/{project_id}/preview")
def tts_project_preview(project_id: str, request: Request, lane: str = "final"):
    store = _store(request)
    try:
        project = store.get(project_id)
        result = compose_project(project, store._dir(project_id), lane=lane)
    except TtsProjectError as exc:
        _raise(exc)
    result["audio_url"] = "/api/tts/projects/%s/preview/audio?lane=%s&rev=%s" % (
        project_id, result["lane"], result["revision"]
    )
    return result


@router.get("/api/tts/projects/{project_id}/preview/audio")
def tts_project_preview_audio(project_id: str, request: Request, lane: str = "final"):
    store = _store(request)
    try:
        project = store.get(project_id)
        lane = "raw" if lane == "raw" else "final"
        path = os.path.join(store._dir(project_id), "preview", lane + ".wav")
        if not os.path.isfile(path):
            compose_project(project, store._dir(project_id), lane=lane, destination=path)
    except TtsProjectError as exc:
        _raise(exc)
    return FileResponse(path, media_type="audio/wav", filename="preview_%s.wav" % lane)


def _tts_service(request: Request) -> TtsService:
    return TtsService(deps.paths(request), deps.settings_manager(request), deps.component_service(request))


@router.get("/api/tts/runtime")
def tts_runtime(request: Request):
    return _tts_service(request).capabilities()


@router.post("/api/tts/projects/{project_id}/chunks/{chunk_id}/synthesize")
async def tts_chunk_synthesize(project_id: str, chunk_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    service = _tts_service(request)
    try:
        result = service.synthesize(project_id, chunk_id, body if isinstance(body, dict) else {})
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/chunks/{chunk_id}/convert")
async def tts_chunk_convert(project_id: str, chunk_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    service = _tts_service(request)
    try:
        result = service.convert_rvc(project_id, chunk_id, body if isinstance(body, dict) else {})
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/chunks/{chunk_id}/qa")
def tts_chunk_qa(project_id: str, chunk_id: str, request: Request):
    service = _tts_service(request)
    try:
        result = service.qa_chunk(project_id, chunk_id)
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/export")
async def tts_project_export(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    service = _tts_service(request)
    try:
        result = service.export_project(project_id, str(body.get("lane") or "final"), bool(body.get("allow_raw")))
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.get("/api/tts/projects/{project_id}/export/audio")
def tts_project_export_audio(project_id: str, request: Request, lane: str = "final"):
    service = _tts_service(request)
    try:
        result = service.export_project(project_id, lane)
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return FileResponse(result["export_path"], media_type="audio/wav", filename=result["filename"])


@router.post("/api/tts/projects/{project_id}/cleanup")
def tts_project_cleanup(project_id: str, request: Request):
    service = _tts_service(request)
    try:
        result = service.cleanup_project(project_id)
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/transcribe")
async def tts_transcribe(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    audio = str((body or {}).get("audio") or "").strip()
    if not audio or not os.path.isfile(audio):
        raise ApiError("tts_audio_missing", "Scegli un file audio di clonazione valido", 422)
    try:
        result = transcribe(deps.paths(request), audio, language="Italian")
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/voice/suggest")
async def tts_voice_suggest(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    service = _tts_service(request)
    try:
        result = service.suggest_voice(project_id, str((body or {}).get("audio") or ""))
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/reference/from-target")
async def tts_reference_from_target(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    service = _tts_service(request)
    try:
        result = service.reference_from_target(project_id, str((body or {}).get("transcript") or ""))
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/convert-all")
def tts_project_convert_all(project_id: str, request: Request):
    service = _tts_service(request)
    try:
        result = service.convert_all(project_id)
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


def _tts_jobs(request: Request) -> TtsJobManager:
    manager = getattr(request.app.state, "tts_jobs", None)
    if manager is None:
        manager = TtsJobManager(deps.paths(request), deps.settings_manager(request), deps.component_service(request))
        request.app.state.tts_jobs = manager
    return manager


@router.post("/api/tts/jobs")
async def tts_job_create(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    try:
        job = _tts_jobs(request).create(
            str(body.get("kind") or ""), str(body.get("project_id") or ""),
            str(body.get("chunk_id") or ""), body.get("payload") if isinstance(body.get("payload"), dict) else {},
        )
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 422)) from exc
    return {"job": job}


@router.get("/api/tts/jobs")
def tts_job_list(request: Request, project_id: str = ""):
    return {"jobs": _tts_jobs(request).list(project_id, limit=20)}


@router.get("/api/tts/jobs/{job_id}")
def tts_job_get(job_id: str, request: Request):
    job = _tts_jobs(request).get(job_id)
    if job is None:
        raise ApiError("tts_job_not_found", "Job TTS non trovato", 404)
    return {"job": job}


@router.post("/api/tts/projects/{project_id}/android")
async def tts_project_android(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    service = _tts_service(request)
    try:
        result = service.send_to_android(project_id, str(body.get("lane") or "final"))
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/variations")
async def tts_variations(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    try:
        job = _tts_jobs(request).create("variations", project_id, "", {
            "feedback": str(body.get("feedback") or ""),
            "scope": str(body.get("scope") or "auto"),
            "chunk_ids": list(body.get("chunk_ids") or []),
            "count": int(body.get("count") or 2),
        })
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 422)) from exc
    return {"job": job}


@router.post("/api/tts/projects/{project_id}/chunks/{chunk_id}/takes/{take_id}/select")
def tts_take_select(project_id: str, chunk_id: str, take_id: str, request: Request):
    service = _tts_service(request)
    try:
        result = service.select_take(project_id, chunk_id, take_id)
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.get("/api/tts/projects/{project_id}/chunks/{chunk_id}/takes/{take_id}/audio")
def tts_take_audio(project_id: str, chunk_id: str, take_id: str, request: Request, kind: str = "raw"):
    store = TtsProjectStore(deps.paths(request))
    try:
        project = store.get(project_id)
    except TtsProjectError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    chunk = next((c for c in project.get("chunks") or [] if c.get("id") == chunk_id), None)
    take = next((t for t in (chunk or {}).get("takes") or [] if t.get("id") == take_id), None)
    if take is None:
        raise ApiError("tts_take_missing", "Take non trovato", 404)
    rel = str(take.get("rvc_path") if kind == "rvc" and take.get("rvc_path") else take.get("raw_path") or "")
    path = rel if os.path.isabs(rel) else os.path.join(store._dir(project_id), rel)
    if not rel or not os.path.isfile(path):
        raise ApiError("tts_take_missing", "Audio del take non trovato", 404)
    return FileResponse(path, media_type="audio/wav", filename="%s_%s_%s.wav" % (chunk_id, take_id, kind))


@router.post("/api/tts/projects/{project_id}/samples")
async def tts_project_sample(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    service = _tts_service(request)
    try:
        result = service.set_sample(project_id, str(body.get("slot") or ""), str(body.get("audio") or ""), str(body.get("transcript") or ""))
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return result


@router.post("/api/tts/projects/{project_id}/samples/assign")
def tts_project_samples_assign(project_id: str, request: Request):
    service = _tts_service(request)
    try:
        return service.assign_samples(project_id)
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc


@router.post("/api/tts/projects/{project_id}/chunks")
async def tts_chunk_add(project_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    store = TtsProjectStore(deps.paths(request))
    try:
        project = store.add_chunk(project_id, str(body.get("after") or ""), str(body.get("text") or "x"))
    except TtsProjectError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return {"project": project}


@router.post("/api/tts/projects/{project_id}/chunks/{chunk_id}/merge")
def tts_chunk_merge(project_id: str, chunk_id: str, request: Request):
    store = TtsProjectStore(deps.paths(request))
    try:
        project = store.merge_chunk_next(project_id, chunk_id)
    except TtsProjectError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
    return {"project": project}

@router.post("/api/tts/assistant")
async def tts_assistant(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    service = _tts_service(request)
    try:
        return {"recommendation": service.recommend_workflow(str(body.get("goal") or ""))}
    except TtsError as exc:
        raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500)) from exc
