"""Aggiornamento applicazione verificato con backup e rollback.

L'archivio di aggiornamento e' uno ZIP con i file dell'app (app/, web/, ...).
Il manifest esterno elenca percorsi e SHA-256; data/, Modelli/, models/ e runtime/
non vengono mai toccati.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import shutil as _shutil
import sys
import tarfile
import time
import urllib.request
import zipfile
from typing import Any, Dict, List, Optional

ALLOWED_TOP = {
    "app", "web", "locales", "requirements", "docs", "tools", "Reaper",
    "launch.py", "install.conf", "run.bat", "run-console.bat", "run.sh",
    "run.command", "setup.bat", "setup.sh", "setup.command", "README.md",
    "ISTRUZIONI.md", "LICENSE", "CHANGELOG.md", "pyproject.toml", ".gitattributes",
}
PROTECTED_TOP = {"data", "Modelli", "models", "runtime", ".git", "da_eliminare"}


class UpdateError(RuntimeError):
    def __init__(self, message: str, code: str = "update_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_manifest(root: str, version: str, remove: List[str] = None) -> Dict[str, Any]:
    files = []
    for top in sorted(ALLOWED_TOP):
        base = os.path.join(root, top)
        if os.path.isfile(base):
            files.append({"path": top.replace("\\", "/"), "sha256": sha256_file(base)})
        elif os.path.isdir(base):
            for folder, dirs, names in os.walk(base):
                dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
                for name in sorted(names):
                    if name.endswith((".pyc", ".tmp", ".log", ".bak")):
                        continue
                    full = os.path.join(folder, name)
                    rel = os.path.relpath(full, root).replace("\\", "/")
                    files.append({"path": rel, "sha256": sha256_file(full)})
    return {"format": 1, "version": str(version), "files": files, "remove": list(remove or [])}


def _check_relative(path: str) -> str:
    path = str(path or "").replace("\\", "/").strip("/")
    if not path or ".." in path.split("/") or path.startswith("/") or ":" in path:
        raise UpdateError("Percorso aggiornamento non valido: %s" % path, "update_path_invalid")
    top = path.split("/", 1)[0]
    if top in PROTECTED_TOP or top not in ALLOWED_TOP:
        raise UpdateError("Percorso non aggiornabile: %s" % path, "update_path_forbidden")
    return path


def apply_update(archive: str, manifest_path: str, root: str, expected_sha256: str = "") -> Dict[str, Any]:
    if not os.path.isfile(archive):
        raise UpdateError("Archivio aggiornamento mancante", "update_package_missing")
    if expected_sha256 and sha256_file(archive).lower() != expected_sha256.lower():
        raise UpdateError("SHA-256 dell'archivio non corrispondente", "update_hash_mismatch")
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    if manifest.get("format") != 1:
        raise UpdateError("Formato manifest non supportato", "update_manifest_invalid")
    files = manifest.get("files") or []
    if not files:
        raise UpdateError("Manifest vuoto", "update_manifest_invalid")
    entries = {}
    for item in files:
        rel = _check_relative(item.get("path"))
        entries[rel] = str(item.get("sha256") or "").lower()
    removed = [_check_relative(path) for path in manifest.get("remove") or []]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    staging = os.path.join(root, ".update", "staging-" + stamp)
    rollback = os.path.join(root, "data", "updates", "rollback-" + stamp)
    os.makedirs(staging, exist_ok=True)
    os.makedirs(rollback, exist_ok=True)
    try:
        with zipfile.ZipFile(archive, "r") as zf:
            names = set(zf.namelist())
            for rel, digest in entries.items():
                if rel not in names:
                    raise UpdateError("File mancante nell'archivio: %s" % rel, "update_package_incomplete")
                target = os.path.join(staging, *rel.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(rel) as source, open(target, "wb") as dest:
                    shutil.copyfileobj(source, dest)
                if sha256_file(target).lower() != digest:
                    raise UpdateError("SHA-256 errato per %s" % rel, "update_hash_mismatch")
        state = {"backed_up": [], "added": [], "removed_backed": []}
        for rel in entries:
            dst = os.path.join(root, *rel.split("/"))
            src = os.path.join(staging, *rel.split("/"))
            if os.path.exists(dst):
                backup = os.path.join(rollback, "files", *rel.split("/"))
                os.makedirs(os.path.dirname(backup), exist_ok=True)
                shutil.copy2(dst, backup)
                state["backed_up"].append(rel)
            else:
                state["added"].append(rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            temp = dst + ".update-tmp"
            shutil.copy2(src, temp)
            os.replace(temp, dst)
            if os.name != "nt" and rel.endswith((".sh", ".command")):
                try:
                    os.chmod(dst, 0o755)
                except OSError:
                    pass
        for rel in removed:
            dst = os.path.join(root, *rel.split("/"))
            if os.path.exists(dst):
                backup = os.path.join(rollback, "files", *rel.split("/"))
                os.makedirs(os.path.dirname(backup), exist_ok=True)
                shutil.copy2(dst, backup)
                state["removed_backed"].append(rel)
                os.remove(dst)
        state.update({"version": manifest.get("version") or "", "time": time.time(), "archive": archive})
        with open(os.path.join(rollback, "rollback.json"), "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
        latest = os.path.join(root, "data", "updates", "last.json")
        with open(latest, "w", encoding="utf-8") as handle:
            json.dump({"rollback": rollback, "version": state["version"], "time": state["time"]}, handle, ensure_ascii=False, indent=2)
        return {"applied": len(entries), "removed": len(removed), "rollback_dir": rollback, "version": state["version"]}
    except UpdateError:
        if os.path.isdir(rollback) and not os.path.isfile(os.path.join(rollback, "rollback.json")):
            shutil.rmtree(rollback, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def rollback_update(root: str, rollback_dir: str = "") -> Dict[str, Any]:
    if not rollback_dir:
        latest = os.path.join(root, "data", "updates", "last.json")
        if not os.path.isfile(latest):
            raise UpdateError("Nessun aggiornamento da annullare", "update_rollback_missing")
        with open(latest, "r", encoding="utf-8") as handle:
            rollback_dir = str(json.load(handle).get("rollback") or "")
    marker = os.path.join(rollback_dir, "rollback.json")
    if not os.path.isfile(marker):
        raise UpdateError("Dati di rollback mancanti", "update_rollback_missing")
    with open(marker, "r", encoding="utf-8") as handle:
        state = json.load(handle)
    restored = 0
    for rel in state.get("added") or []:
        target = os.path.join(root, *rel.split("/"))
        if os.path.isfile(target):
            os.remove(target)
    for rel in list(state.get("backed_up") or []) + list(state.get("removed_backed") or []):
        backup = os.path.join(rollback_dir, "files", *rel.split("/"))
        if os.path.isfile(backup):
            target = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(backup, target)
            restored += 1
    return {"restored": restored, "version": state.get("version") or ""}

GITHUB_REPO = "Nicotina4ever/rvc-portable"
GITHUB_API = "https://api.github.com/repos/%s/releases/latest" % GITHUB_REPO


def version_tuple(value: str) -> tuple:
    import re

    parts = re.findall(r"\d+", str(value or ""))
    return tuple(int(part) for part in parts[:4]) or (0,)


def select_release_asset(assets: List[Dict[str, Any]], platform: str = "") -> Optional[Dict[str, Any]]:
    platform = platform or sys.platform
    if platform.startswith("win"):
        suffix, word = ".zip", "windows"
    elif platform == "darwin":
        suffix, word = ".tar.gz", "macos"
    else:
        suffix, word = ".tar.gz", "linux"
    for asset in assets or []:
        name = str(asset.get("name") or "").lower()
        if name.startswith("rvc-portable-") and word in name and name.endswith(suffix):
            return asset
    return None


def parse_sha256sums(text: str, filename: str) -> str:
    for line in str(text or "").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            name = parts[-1].lstrip("*")
            if name == filename:
                return parts[0].lower()
    return ""


def _download(url: str, destination: str, timeout: int = 300) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "rvc-portable-updater"})
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    tmp = destination + ".part"
    with urllib.request.urlopen(req, timeout=timeout) as response, open(tmp, "wb") as handle:
        _shutil.copyfileobj(response, handle, length=1024 * 1024)
    os.replace(tmp, destination)


def check_github_update(paths, current_version: str, timeout: int = 20) -> Dict[str, Any]:
    from . import __version__ as app_version

    current = str(current_version or app_version)
    req = urllib.request.Request(GITHUB_API, headers={"User-Agent": "rvc-portable-updater", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    latest = str(data.get("tag_name") or data.get("name") or "").lstrip("vV")
    assets = data.get("assets") or []
    asset = select_release_asset(assets)
    sums = next((a for a in assets if str(a.get("name") or "").upper() == "SHA256SUMS"), None)
    return {
        "current": current, "latest": latest,
        "available": bool(latest and version_tuple(latest) > version_tuple(current)),
        "tag": str(data.get("tag_name") or ""), "release_url": str(data.get("html_url") or ""),
        "notes": str(data.get("body") or "")[:2000],
        "asset_name": str((asset or {}).get("name") or ""),
        "asset_url": str((asset or {}).get("browser_download_url") or ""),
        "sha_url": str((sums or {}).get("browser_download_url") or ""),
    }


def _prepare_release_archive(archive: str, version: str, workdir: str) -> tuple:
    os.makedirs(workdir, exist_ok=True)
    is_zip = archive.lower().endswith(".zip")
    if is_zip:
        opener = zipfile.ZipFile(archive, "r")
    else:
        opener = tarfile.open(archive, "r:gz")
    with opener as archive_obj:
        if is_zip:
            names = archive_obj.namelist()
        else:
            names = [m.name for m in archive_obj.getmembers() if m.isfile()]
        prefix = ""
        if names:
            first = names[0].replace("\\", "/").split("/")[0]
            if first and all(name.replace("\\", "/").startswith(first + "/") for name in names):
                prefix = first + "/"
        normalized_zip = os.path.join(workdir, "update-normalized.zip")
        files = []
        with zipfile.ZipFile(normalized_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as out:
            for raw_name in names:
                name = raw_name.replace("\\", "/")
                if prefix and name.startswith(prefix):
                    rel = name[len(prefix):]
                else:
                    rel = name
                if not rel or rel.endswith("/"):
                    continue
                try:
                    rel = _check_relative(rel)
                except UpdateError:
                    continue
                target = os.path.join(workdir, "src", *rel.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                if is_zip:
                    with archive_obj.open(raw_name) as src, open(target, "wb") as dst:
                        _shutil.copyfileobj(src, dst)
                else:
                    member = archive_obj.getmember(raw_name)
                    src = archive_obj.extractfile(member)
                    with src, open(target, "wb") as dst:
                        _shutil.copyfileobj(src, dst)
                out.write(target, rel)
                files.append({"path": rel, "sha256": sha256_file(target)})
    manifest_path = os.path.join(workdir, "update-manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump({"format": 1, "version": str(version), "files": files, "remove": []}, handle, ensure_ascii=False)
    return normalized_zip, manifest_path


def install_github_update(paths, current_version: str) -> Dict[str, Any]:
    info = check_github_update(paths, current_version)
    if not info["available"]:
        return {"updated": False, **info}
    if not info["asset_name"] or not info["asset_url"]:
        raise UpdateError("La release GitHub non contiene l'archivio per questo sistema", "update_asset_missing")
    work = os.path.join(paths.data_dir, "updates", "downloads", info["latest"])
    os.makedirs(work, exist_ok=True)
    archive = os.path.join(work, info["asset_name"])
    _download(info["asset_url"], archive)
    expected = ""
    if info.get("sha_url"):
        sums_path = os.path.join(work, "SHA256SUMS")
        _download(info["sha_url"], sums_path)
        with open(sums_path, "r", encoding="utf-8", errors="replace") as handle:
            expected = parse_sha256sums(handle.read(), info["asset_name"])
    if expected and sha256_file(archive).lower() != expected:
        raise UpdateError("SHA-256 dell'archivio scaricato non corrispondente", "update_hash_mismatch")
    normalized_zip, manifest_path = _prepare_release_archive(archive, info["latest"], work)
    result = apply_update(normalized_zip, manifest_path, paths.app_root, "")
    result["version"] = info["latest"]
    result["updated"] = True
    result["restart_required"] = True
    return result
