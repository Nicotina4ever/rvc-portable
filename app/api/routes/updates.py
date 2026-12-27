"""Aggiornamenti applicazione: stato, applica pacchetto verificato, rollback."""

from __future__ import annotations

import json
import os

from fastapi import APIRouter, Request

from ... import __version__
from ...updates import UpdateError, apply_update, check_github_update, install_github_update, rollback_update
from .. import deps
from ..errors import ApiError

router = APIRouter(tags=["updates"])


def _status(paths) -> dict:
    last = {}
    last_path = os.path.join(paths.data_dir, "updates", "last.json")
    if os.path.isfile(last_path):
        try:
            with open(last_path, "r", encoding="utf-8") as handle:
                last = json.load(handle)
        except (OSError, ValueError):
            last = {}
    rollback = str(last.get("rollback") or "")
    return {
        "version": __version__,
        "last_update": last or None,
        "rollback_available": bool(rollback and os.path.isdir(rollback)),
    }


@router.get("/api/updates/status")
def updates_status(request: Request):
    return _status(deps.paths(request))


@router.post("/api/updates/apply")
async def updates_apply(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    body = body if isinstance(body, dict) else {}
    archive = str(body.get("archive") or "").strip()
    manifest = str(body.get("manifest") or "").strip()
    sha256 = str(body.get("sha256") or "").strip()
    if not archive or not manifest:
        raise ApiError("update_package_missing", "Indica archivio e manifest dell'aggiornamento", 422)
    try:
        return apply_update(archive, manifest, deps.paths(request).app_root, sha256)
    except UpdateError as exc:
        raise ApiError(exc.code, exc.message, 422) from exc


@router.post("/api/updates/rollback")
def updates_rollback(request: Request):
    try:
        return rollback_update(deps.paths(request).app_root)
    except UpdateError as exc:
        raise ApiError(exc.code, exc.message, 422) from exc


@router.get("/api/updates/check")
def updates_check(request: Request):
    try:
        return check_github_update(deps.paths(request), __version__)
    except Exception as exc:
        raise ApiError("update_check_failed", "Controllo aggiornamenti non riuscito: %s" % exc, 502) from exc


@router.post("/api/updates/install")
def updates_install(request: Request):
    try:
        return install_github_update(deps.paths(request), __version__)
    except UpdateError as exc:
        raise ApiError(exc.code, exc.message, 422) from exc
    except Exception as exc:
        raise ApiError("update_failed", "Aggiornamento non riuscito: %s" % exc, 500) from exc
