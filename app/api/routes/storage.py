"""Rotte dello spazio occupato dalla cartella del progetto."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from ... import storage
from .. import deps

router = APIRouter(tags=["storage"])


def _services(request: Request):
    return (
        deps.paths(request),
        getattr(request.app.state, "training_service", None),
        getattr(request.app.state, "component_service", None),
    )


@router.get("/api/storage")
def storage_report(request: Request) -> Any:
    paths, training_service, component_service = _services(request)
    return storage.report(paths, training_service, component_service)


@router.post("/api/storage/clean")
async def storage_clean(request: Request) -> Any:
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    ids = (body or {}).get("ids")
    if ids is not None and not isinstance(ids, list):
        ids = None
    paths, training_service, component_service = _services(request)
    return storage.clean(paths, ids, training_service, component_service)
