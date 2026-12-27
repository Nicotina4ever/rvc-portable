"""Spazio liberabile nella cartella del progetto (cache, temporanei, job chiusi)."""

from __future__ import annotations

import os
import shutil
from typing import Any, Dict, List, Optional

from .paths import AppPaths


def _tree_bytes(path: str) -> int:
    total = 0
    if not path or not os.path.isdir(path):
        return total
    for base, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


def _clear_dir(path: str) -> int:
    if not path or not os.path.isdir(path):
        return 0
    freed = 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_dir(follow_symlinks=False):
                    freed += _tree_bytes(entry.path)
                    shutil.rmtree(entry.path, ignore_errors=True)
                else:
                    freed += entry.stat().st_size
                    os.unlink(entry.path)
            except OSError:
                pass
    except OSError:
        pass
    return freed


def _safe_root(paths: AppPaths) -> str:
    return os.path.abspath(paths.app_root)


def _within(paths: AppPaths, path: str) -> bool:
    try:
        root = _safe_root(paths)
        target = os.path.abspath(path)
        return os.path.commonpath([root, target]) == root
    except ValueError:
        return False


def report(paths: AppPaths, training_service=None, component_service=None) -> Dict[str, Any]:
    items: List[Dict[str, Any]] = []

    temp_roots = [
        paths.tmp_dir,
        os.path.join(paths.app_root, ".tmp"),
        paths.cache_dir,
        os.path.join(paths.data_dir, "downloads"),
    ]
    temp_bytes = sum(_tree_bytes(path) for path in temp_roots if _within(paths, path))
    items.append({
        "id": "temp",
        "title": "Temporanei e cache",
        "bytes": temp_bytes,
        "description": "Download interrotti, cache onde e file di setup. Si rigenerano da soli.",
        "safe": True,
    })

    model_roots = [
        os.path.join(paths.models_cache_dir, ".downloads"),
        os.path.join(paths.models_cache_dir, ".staging"),
    ]
    models_bytes = sum(_tree_bytes(path) for path in model_roots if _within(paths, path))
    downloading = False
    if component_service is not None:
        try:
            downloading = any(item.get("status") == "downloading" for item in component_service.list_components())
        except Exception:
            downloading = False
    items.append({
        "id": "models_cache",
        "title": "Cache download modelli",
        "bytes": models_bytes,
        "description": (
            "Archivi e file parziali già verificati. La pulizia e' sospesa durante un download."
            if downloading
            else "Archivi e file parziali già verificati. I modelli installati restano in models/."
        ),
        "safe": not downloading,
    })

    tts_bytes = 0
    tts_root = os.path.join(paths.data_dir, "tts", "projects")
    if os.path.isdir(tts_root):
        for project in os.scandir(tts_root):
            if project.is_dir():
                for sub in ("preview", "exports"):
                    folder = os.path.join(project.path, sub)
                    if _within(paths, folder):
                        tts_bytes += _tree_bytes(folder)
    items.append({"id": "tts_preview", "title": "Anteprime ed export TTS",
                  "bytes": tts_bytes, "description": "WAV di anteprima ed export dei progetti TTS; si rigenerano dall anteprima.", "safe": True})

    training_bytes = 0
    if training_service is not None:
        try:
            training_bytes = int(training_service.terminal_cache_bytes())
        except Exception:
            training_bytes = 0
    items.append({
        "id": "training_cache",
        "title": "Cache job di training chiusi",
        "bytes": training_bytes,
        "description": "Dataset copiato, feature e checkpoint intermedi di job conclusi. Dopo la pulizia non sono piu' riprendibili.",
        "safe": True,
    })

    total = sum(int(item["bytes"]) for item in items)
    try:
        free_gb = round(shutil.disk_usage(paths.app_root).free / 1024**3, 2)
    except OSError:
        free_gb = None
    return {
        "items": items,
        "total_bytes": total,
        "disk_free_gb": free_gb,
        "models_dir": paths.models_cache_dir,
    }


def clean(paths: AppPaths, ids: Optional[List[str]] = None, training_service=None, component_service=None) -> Dict[str, Any]:
    selected = set(ids) if ids is not None else {"temp", "models_cache", "training_cache", "tts_preview"}
    before = report(paths, training_service, component_service)
    freed = 0
    notes: List[str] = []

    if "temp" in selected:
        for path in (
            paths.tmp_dir,
            os.path.join(paths.app_root, ".tmp"),
            paths.cache_dir,
            os.path.join(paths.data_dir, "downloads"),
        ):
            if _within(paths, path):
                freed += _clear_dir(path)
        notes.append("temp")
    if "models_cache" in selected:
        if component_service is not None:
            try:
                if any(item.get("status") == "downloading" for item in component_service.list_components()):
                    notes.append("models_cache_sospeso")
                    selected.discard("models_cache")
            except Exception:
                pass
        if "models_cache" in selected:
            for path in (
                os.path.join(paths.models_cache_dir, ".downloads"),
                os.path.join(paths.models_cache_dir, ".staging"),
            ):
                if _within(paths, path):
                    freed += _clear_dir(path)
            notes.append("models_cache")
    if "tts_preview" in selected:
        tts_root = os.path.join(paths.data_dir, "tts", "projects")
        if os.path.isdir(tts_root):
            for project in os.scandir(tts_root):
                if project.is_dir():
                    for sub in ("preview", "exports"):
                        folder = os.path.join(project.path, sub)
                        if _within(paths, folder):
                            freed += _clear_dir(folder)
        notes.append("tts_preview")
    if "training_cache" in selected and training_service is not None:
        try:
            result = training_service.clean_terminal_caches()
            freed += int(round(float(result.get("freed_mb") or 0.0) * 1024 * 1024))
            notes.append("training_cache")
        except Exception:
            pass
    after = report(paths, training_service, component_service)
    return {
        "freed_bytes": max(freed, max(0, int(before["total_bytes"]) - int(after["total_bytes"]))),
        "notes": notes,
        "items": after["items"],
        "total_bytes": after["total_bytes"],
        "disk_free_gb": after["disk_free_gb"],
        "models_dir": paths.models_cache_dir,
    }
