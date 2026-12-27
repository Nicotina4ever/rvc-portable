"""Rotte dei componenti opzionali (pesi training, runtime e modelli TTS)."""

from __future__ import annotations

import shutil

from fastapi import APIRouter, Request

from ...components import ComponentError
from ..errors import ApiError

router = APIRouter(tags=["components"])

_STATUS = {
    "component_not_found": 404,
    "component_catalog_invalid": 500,
    "component_busy": 409,
    "component_download_failed": 502,
    "component_hash_mismatch": 502,
    "component_size_mismatch": 502,
    "component_archive_invalid": 422,
}


def _service(request: Request):
    service = getattr(request.app.state, "component_service", None)
    if service is None:
        raise ApiError("component_unavailable", "Servizio componenti non disponibile", 503)
    return service


def _raise(exc: ComponentError):
    raise ApiError(exc.code, exc.message, _STATUS.get(exc.code, 500))


def _training_busy(request: Request) -> bool:
    training = getattr(request.app.state, "training_service", None)
    if training is None:
        return False
    try:
        return any(job.get("status") in ("queued", "running") for job in training.list_jobs())
    except Exception:
        return False


def _payload(request: Request):
    service = _service(request)
    items = service.list_components()
    try:
        disk = shutil.disk_usage(service.paths.data_dir)
        free_gb = round(disk.free / 1024**3, 2)
    except OSError:
        free_gb = None
    return {
        "schema": service.catalog.get("schema", 1),
        "catalog_version": service.catalog.get("catalog_version", ""),
        "components": items,
        "disk_free_gb": free_gb,
    }


@router.get("/api/components")
def get_components(request: Request):
    return _payload(request)


@router.post("/api/components/{component_id}/download")
def post_component_download(component_id: str, request: Request):
    service = _service(request)
    try:
        item = service.download(component_id)
    except ComponentError as exc:
        _raise(exc)
    return {"component": item, **_payload(request)}


@router.post("/api/components/{component_id}/remove")
def post_component_remove(component_id: str, request: Request):
    service = _service(request)
    if _training_busy(request):
        raise ApiError("component_busy", "C'e' un training attivo: attendi o annullalo prima di rimuovere i pesi", 409)
    try:
        item = service.remove(component_id)
    except ComponentError as exc:
        _raise(exc)
    return {"component": item, **_payload(request)}
