"""Download, verifica e rimozione dei componenti dichiarati nel catalogo.

I componenti training vivono in ``data/training/assets/<famiglia>/``. Il
catalogo include URL, dimensione e SHA-256 di ogni file; un file non verificato
non viene mai spostato nella cartella finale.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import threading
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from typing import Any, Callable, Dict, List, Optional

LOGGER = logging.getLogger("rvc.components")
CATALOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog.json")
USER_AGENT = "RVC-Portable/components"
CHUNK = 1024 * 1024


class ComponentError(RuntimeError):
    def __init__(self, message: str, code: str = "component_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def load_catalog(path: str = CATALOG_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("components"), dict):
        raise ComponentError("Catalogo componenti non valido", "component_catalog_invalid")
    return data


def _sha256_file(path: str, progress: Optional[Callable[[int], None]] = None) -> str:
    digest = hashlib.sha256()
    total = 0
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
            total += len(block)
            if progress:
                progress(total)
    return digest.hexdigest()


class ComponentService:
    def __init__(
        self,
        paths,
        settings=None,
        logger: Optional[logging.Logger] = None,
        busy_check: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.paths = paths
        self.settings = settings
        self.logger = logger or LOGGER
        self.busy_check = busy_check
        self.catalog_path = CATALOG_PATH
        self.catalog = load_catalog(self.catalog_path)
        self.assets_root = paths.models_cache_dir
        self.downloads_root = os.path.join(self.assets_root, ".downloads")
        self.markers_root = os.path.join(self.assets_root, ".components")
        self._lock = threading.RLock()
        self._tasks: Dict[str, Dict[str, Any]] = {}

    # ------------------------------------------------------------- catalogo
    def catalog_component(self, component_id: str) -> Dict[str, Any]:
        component = self.catalog.get("components", {}).get(component_id)
        if not isinstance(component, dict):
            raise ComponentError("Componente sconosciuto: %s" % component_id, "component_not_found")
        return component

    def _component_root(self, component: Dict[str, Any]) -> str:
        return self.paths.app_root if str(component.get("install_root") or "") == "app" else self.assets_root

    def _component_target(self, component: Dict[str, Any], relative_path: str) -> str:
        root = self._component_root(component)
        target = os.path.normpath(os.path.join(root, relative_path))
        if os.path.commonpath([os.path.normpath(root), target]) != os.path.normpath(root):
            raise ComponentError("Percorso componente non sicuro", "component_archive_invalid")
        return target

    def _marker_path(self, component_id: str) -> str:
        return os.path.join(self.markers_root, component_id + ".json")

    def _read_marker(self, component_id: str) -> Optional[Dict[str, Any]]:
        try:
            with open(self._marker_path(component_id), "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def _files_present(self, component: Dict[str, Any], marker: Optional[Dict[str, Any]]) -> bool:
        if not marker or marker.get("version") != component.get("version"):
            return False
        if component.get("tree"):
            root = self._component_root(component)
            if not marker.get("paths"):
                return False
            for rel in marker.get("paths") or []:
                target = self._component_target(component, str(rel))
                if not os.path.isdir(target):
                    return False
            return True
        entries = marker.get("files")
        if not isinstance(entries, list) or len(entries) != len(component.get("files") or []):
            return False
        for entry in entries:
            try:
                relative = str(entry.get("path") or "")
                target = os.path.normpath(os.path.join(self.assets_root, relative))
                root = os.path.normpath(self.assets_root)
                if os.path.commonpath([root, target]) != root:
                    return False
                if not os.path.isfile(target) or os.path.getsize(target) != int(entry.get("size") or 0):
                    return False
            except (OSError, ValueError):
                return False
        return True

    def _catalog_files(self, component: Dict[str, Any]) -> List[Dict[str, Any]]:
        files: List[Dict[str, Any]] = []
        family = str(component.get("family") or "")
        for item in component.get("files") or []:
            info = dict(item)
            prefix = "training" if component.get("kind") == "training-assets" else str(component.get("install_subdir") or "")
            info.setdefault("relative_path", "/".join(part for part in (prefix, family, info.get("name")) if part))
            files.append(info)
        return files

    def status(self, component_id: str) -> Dict[str, Any]:
        component = self.catalog_component(component_id)
        marker = self._read_marker(component_id)
        installed = self._files_present(component, marker)
        files = self._catalog_files(component)
        total = int((component.get("archive") or {}).get("size") or sum(int(f.get("size") or 0) for f in files))
        with self._lock:
            task = self._tasks.get(component_id) or {}
            state = task.get("state") or ""
            progress = task.get("progress")
            error = task.get("error") or ""
            downloaded = task.get("downloaded") or 0
        return {
            "id": component_id,
            "title": component.get("title") or component_id,
            "kind": component.get("kind") or "",
            "version": component.get("version") or "",
            "required": bool(component.get("required")),
            "family": component.get("family") or "",
            "sample_rate": component.get("sample_rate"),
            "model_version": component.get("model_version") or "",
            "license": component.get("license") or "",
            "status": "installed" if installed else ("downloading" if state in ("queued", "downloading", "verifying") else "missing"),
            "installed": installed,
            "installed_bytes": (total if component.get("tree") else sum(int(f.get("size") or 0) for f in files)) if installed else 0,
            "size_bytes": total,
            "progress": progress if not installed else 100,
            "downloaded_bytes": downloaded,
            "error": error if not installed else "",
        }

    def list_components(self) -> List[Dict[str, Any]]:
        return [self.status(cid) for cid in self.catalog.get("components", {})]

    def required_missing(self) -> List[Dict[str, Any]]:
        return [item for item in self.list_components() if item["required"] and not item["installed"]]

    def adopt(self, component_id: str) -> Dict[str, Any]:
        """Registra file gia' presenti e verificati (migrazione/installazioni locali)."""
        component = self.catalog_component(component_id)
        if component.get("tree"):
            paths = []
            for rel in component.get("remove_paths") or []:
                target = self._component_target(component, str(rel))
                if not os.path.isdir(target):
                    raise ComponentError("Cartella runtime mancante: %s" % rel, "component_missing")
                paths.append(str(rel))
            os.makedirs(self.markers_root, exist_ok=True)
            marker = {"component_id": component_id, "version": str(component.get("version") or ""),
                      "family": "", "files": [], "paths": paths,
                      "size": int((component.get("archive") or {}).get("size") or 0), "installed_at": time.time()}
            marker_path = self._marker_path(component_id)
            temp = marker_path + ".tmp"
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump(marker, handle, ensure_ascii=False, indent=2)
            os.replace(temp, marker_path)
            return self.status(component_id)
        files = self._catalog_files(component)
        marker_files = []
        for item in files:
            target = os.path.join(self.assets_root, str(item["relative_path"]))
            if not os.path.isfile(target) or os.path.getsize(target) != int(item.get("size") or 0):
                raise ComponentError("File mancante o dimensione errata: %s" % item.get("name"), "component_missing")
            if _sha256_file(target).lower() != str(item.get("sha256") or "").lower():
                raise ComponentError("Hash errato: %s" % item.get("name"), "component_hash_mismatch")
            marker_files.append({"name": str(item.get("name")),
                                 "path": str(item["relative_path"]),
                                 "sha256": str(item.get("sha256")),
                                 "size": int(item.get("size") or 0)})
        os.makedirs(self.markers_root, exist_ok=True)
        marker = {"component_id": component_id, "version": str(component.get("version") or ""),
                  "family": str(component.get("family") or ""), "files": marker_files,
                  "size": sum(int(item.get("size") or 0) for item in files), "installed_at": time.time()}
        marker_path = self._marker_path(component_id)
        temp = marker_path + ".tmp"
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(marker, handle, ensure_ascii=False, indent=2)
        os.replace(temp, marker_path)
        return self.status(component_id)

    # ------------------------------------------------------------- download
    def _set_task(self, component_id: str, **fields: Any) -> None:
        with self._lock:
            task = self._tasks.setdefault(component_id, {})
            task.update(fields)

    def download(self, component_id: str) -> Dict[str, Any]:
        self.catalog_component(component_id)
        if self.status(component_id)["installed"]:
            return self.status(component_id)
        with self._lock:
            task = self._tasks.get(component_id)
            if task and task.get("state") in ("queued", "downloading", "verifying"):
                return self.status(component_id)
            self._tasks[component_id] = {"state": "queued", "progress": 0.0, "error": "", "downloaded": 0}
            thread = threading.Thread(
                target=self._install_worker,
                args=(component_id,),
                name="rvc-component-%s" % component_id,
                daemon=True,
            )
            thread.start()
        return self.status(component_id)

    def ensure_sync(self, component_id: str, timeout: Optional[float] = None) -> Dict[str, Any]:
        self.catalog_component(component_id)
        if self.status(component_id)["installed"]:
            return self.status(component_id)
        self.download(component_id)
        deadline = time.time() + timeout if timeout else None
        while True:
            status = self.status(component_id)
            if status["installed"]:
                return status
            state = (self._tasks.get(component_id) or {}).get("state")
            if state == "error":
                raise ComponentError(status.get("error") or "Download componente fallito", "component_download_failed")
            if deadline and time.time() > deadline:
                raise ComponentError("Timeout download componente: %s" % component_id, "component_timeout")
            time.sleep(0.25)

    def _install_worker(self, component_id: str) -> None:
        try:
            component = self.catalog_component(component_id)
            self._set_task(component_id, state="downloading", progress=0.0, error="", downloaded=0)
            self.logger.info("installazione componente %s", component_id)
            marker = self._install_tree(component) if component.get("tree") else self._install_component(component)
            self._set_task(component_id, state="installed", progress=100.0, error="", downloaded=marker.get("size") or 0)
            self.logger.info("componente installato: %s", component_id)
        except ComponentError as exc:
            self._set_task(component_id, state="error", error=exc.message)
            self.logger.warning("componente %s: %s", component_id, exc.message)
        except Exception as exc:  # pragma: no cover - errore imprevisto
            self._set_task(component_id, state="error", error=str(exc))
            self.logger.exception("installazione componente %s fallita", component_id)

    def _progress_callback(self, component_id: str, total: int) -> Callable[[int], None]:
        last = [0.0]

        def update(done_bytes: int) -> None:
            now = time.time()
            if now - last[0] < 0.2:
                return
            last[0] = now
            pct = min(99.0, done_bytes * 100.0 / total) if total > 0 else 0.0
            self._set_task(component_id, state="downloading", progress=round(pct, 1), downloaded=done_bytes)

        return update

    def _download_file(
        self,
        component_id: str,
        url: str,
        destination: str,
        expected_sha: str,
        expected_size: int,
        progress: Callable[[int], None],
        mirrors: Optional[List[str]] = None,
    ) -> None:
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        partial = destination + ".part"
        urls = [url] + [m for m in (mirrors or []) if m and m != url]
        errors: List[str] = []
        for candidate in urls:
            for attempt in range(3):
                try:
                    existing = os.path.getsize(partial) if os.path.isfile(partial) else 0
                    if expected_size and existing > expected_size:
                        os.remove(partial)
                        existing = 0
                    headers = {"User-Agent": USER_AGENT}
                    if existing:
                        headers["Range"] = "bytes=%d-" % existing
                    request = urllib.request.Request(candidate, headers=headers)
                    with urllib.request.urlopen(request, timeout=60) as response:
                        status = getattr(response, "status", 200)
                        mode = "ab" if existing and status == 206 else "wb"
                        if mode == "wb":
                            existing = 0
                        done = existing
                        with open(partial, mode) as handle:
                            while True:
                                block = response.read(CHUNK)
                                if not block:
                                    break
                                handle.write(block)
                                done += len(block)
                                progress(min(done, expected_size or done))
                    if expected_size and os.path.getsize(partial) != expected_size:
                        raise ComponentError(
                            "Dimensione non corrispondente per %s (%d != %d)"
                            % (os.path.basename(destination), os.path.getsize(partial), expected_size),
                            "component_size_mismatch",
                        )
                    digest = _sha256_file(partial)
                    if expected_sha and digest.lower() != expected_sha.lower():
                        try:
                            os.remove(partial)
                        except OSError:
                            pass
                        raise ComponentError(
                            "SHA-256 non corrispondente per %s" % os.path.basename(destination),
                            "component_hash_mismatch",
                        )
                    os.replace(partial, destination)
                    return
                except ComponentError as exc:
                    errors.append(exc.message)
                    if "hash" in exc.code or "size" in exc.code:
                        # Un file corrotto non si riprova all'infinito: riscarica da zero una volta.
                        try:
                            if os.path.isfile(partial):
                                os.remove(partial)
                        except OSError:
                            pass
                    if attempt == 2:
                        break
                    time.sleep(0.5 * (attempt + 1))
                except (urllib.error.URLError, OSError, TimeoutError) as exc:
                    errors.append(str(exc))
                    if attempt == 2:
                        break
                    time.sleep(0.8 * (attempt + 1))
        raise ComponentError(
            "Download fallito per %s: %s"
            % (os.path.basename(destination), errors[-1] if errors else "errore sconosciuto"),
            "component_download_failed",
        )

    def _download_archive_full(self, component_id: str, archive: Dict[str, Any], destination: str, progress: Callable[[int], None]) -> None:
        parts = archive.get("parts") or []
        if not parts:
            self._download_file(component_id, str(archive.get("url") or ""), destination, str(archive.get("sha256") or ""), int(archive.get("size") or 0), progress, mirrors=archive.get("mirrors") or [])
            return
        os.makedirs(self.downloads_root, exist_ok=True)
        base_url = str(archive.get("url") or "")
        collected = b""
        for index, part in enumerate(parts, start=1):
            part_url = "%s.%03d" % (base_url, index)
            part_path = os.path.join(self.downloads_root, "%s.part%03d" % (component_id, index))
            self._download_file(component_id, part_url, part_path, str(part.get("sha256") or ""), int(part.get("size") or 0),
                                lambda done, i=index: progress(int(sum(int(p.get("size") or 0) for p in parts[: i - 1])) + done))
            with open(part_path, "rb") as handle:
                block = handle.read(1024 * 1024)
                while block:
                    collected += block
                    block = handle.read(1024 * 1024)
            os.remove(part_path)
        digest = hashlib.sha256(collected).hexdigest()
        if str(archive.get("sha256") or "").lower() != digest.lower() or len(collected) != int(archive.get("size") or 0):
            raise ComponentError("SHA-256/dimensione archivio non corrispondenti", "component_hash_mismatch")
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        with open(destination, "wb") as handle:
            handle.write(collected)

    def _install_tree(self, component: Dict[str, Any]) -> Dict[str, Any]:
        component_id = str(component["id"])
        archive = component.get("archive") or {}
        total = int(archive.get("size") or 0)
        archive_path = os.path.join(self.downloads_root, os.path.basename(str(archive.get("url") or "archive.zip")))
        downloaded = [0]
        def overall(done: int) -> None:
            downloaded[0] = max(downloaded[0], done)
            self._set_task(component_id, state="downloading", progress=min(99.0, round(done * 100.0 / total, 1)) if total else 0.0, downloaded=downloaded[0])
        staging = os.path.join(self.assets_root, ".staging", component_id)
        shutil.rmtree(staging, ignore_errors=True)
        try:
            self._download_archive_full(component_id, archive, archive_path, overall)
            self._set_task(component_id, state="verifying", progress=99.0)
            self._safe_extract(archive_path, staging)
            paths = []
            for rel in component.get("remove_paths") or []:
                rel = str(rel).replace("\\", "/")
                src = os.path.join(staging, *rel.split("/"))
                if not os.path.isdir(src):
                    raise ComponentError("Cartella mancante nell'archivio: %s" % rel, "component_archive_invalid")
                dst = self._component_target(component, rel)
                backup = None
                if os.path.isdir(dst):
                    backup = dst + ".old-" + uuid.uuid4().hex[:6]
                    os.replace(dst, backup)
                try:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.move(src, dst)
                except Exception:
                    if backup and not os.path.isdir(dst):
                        os.replace(backup, dst)
                    raise
                if backup:
                    shutil.rmtree(backup, ignore_errors=True)
                paths.append(rel)
            try:
                os.remove(archive_path)
            except OSError:
                pass
            marker = {"component_id": component_id, "version": str(component.get("version") or ""),
                      "family": "", "files": [], "paths": paths, "size": total, "installed_at": time.time()}
            marker_path = self._marker_path(component_id)
            temp = marker_path + ".tmp"
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump(marker, handle, ensure_ascii=False, indent=2)
            os.replace(temp, marker_path)
            return marker
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _safe_extract(self, archive: str, staging: str) -> None:
        root = os.path.abspath(staging)
        with zipfile.ZipFile(archive, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                target = os.path.abspath(os.path.join(root, *info.filename.replace("\\", "/").split("/")))
                if os.path.commonpath([root, target]) != root:
                    raise ComponentError("Archivio componente non sicuro", "component_archive_invalid")
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(info, "r") as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, CHUNK)

    def _install_component(self, component: Dict[str, Any]) -> Dict[str, Any]:
        component_id = str(component["id"])
        files = self._catalog_files(component)
        archive = component.get("archive")
        os.makedirs(self.assets_root, exist_ok=True)
        os.makedirs(self.downloads_root, exist_ok=True)
        os.makedirs(self.markers_root, exist_ok=True)
        total_size = 0
        for item in files:
            total_size += int(item.get("size") or 0)
        downloaded = [0]

        def overall(done: int) -> None:
            downloaded[0] = max(downloaded[0], done)
            self._set_task(component_id, state="downloading", progress=min(99.0, round(downloaded[0] * 100.0 / total_size, 1)) if total_size else 0.0, downloaded=downloaded[0])

        marker_files: List[Dict[str, Any]] = []
        staging = os.path.join(self.assets_root, ".staging", component_id + "-" + uuid.uuid4().hex[:8])
        try:
            archive_remove = ""
            if archive:
                # Archivio unico (pacchetto incluso nell'installer).
                archive_url = str(archive.get("url") or "")
                archive_sha = str(archive.get("sha256") or "")
                archive_size = int(archive.get("size") or 0)
                local_override = os.getenv("RVC_TRAINING_PACK", "").strip()
                if local_override and component_id == "training-pretrained-v2-48k" and os.path.isfile(local_override):
                    archive_path = local_override
                    digest = _sha256_file(archive_path)
                    if archive_sha and digest.lower() != archive_sha.lower():
                        raise ComponentError("RVC_TRAINING_PACK con SHA-256 errato", "component_hash_mismatch")
                else:
                    if not archive_url:
                        raise ComponentError("URL archivio mancante nel catalogo", "component_catalog_invalid")
                    archive_path = os.path.join(self.downloads_root, os.path.basename(archive_url))
                    archive_remove = archive_path
                    self._download_file(
                        component_id,
                        archive_url,
                        archive_path,
                        archive_sha,
                        archive_size,
                        overall,
                        mirrors=archive.get("mirrors") or [],
                    )
                self._set_task(component_id, state="verifying", progress=99.0)
                self._safe_extract(archive_path, staging)
                family = str(component.get("family") or "")
                for item in files:
                    name = str(item["name"])
                    candidate = os.path.join(staging, family, name)
                    if not os.path.isfile(candidate):
                        # alcuni archivi possono non avere il prefisso
                        candidate = os.path.join(staging, name)
                    if not os.path.isfile(candidate):
                        raise ComponentError("File mancante nell'archivio: %s" % name, "component_archive_invalid")
                    digest = _sha256_file(candidate)
                    if digest.lower() != str(item.get("sha256") or "").lower():
                        raise ComponentError("SHA-256 errato per %s" % name, "component_hash_mismatch")
                    target = os.path.join(self.assets_root, str(item["relative_path"]))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    os.replace(candidate, target)
                    marker_files.append({
                        "name": name,
                        "path": str(item["relative_path"]),
                        "sha256": digest,
                        "size": int(os.path.getsize(target)),
                    })
            else:
                family = str(component.get("family") or "")
                downloaded_here: List[tuple] = []
                for item in files:
                    name = str(item["name"])
                    local = os.path.join(self.downloads_root, component_id, name)
                    expected_size = int(item.get("size") or 0)
                    expected_sha = str(item.get("sha256") or "")
                    if not (os.path.isfile(local) and os.path.getsize(local) == expected_size and _sha256_file(local).lower() == expected_sha.lower()):
                        self._download_file(
                            component_id,
                            str(item.get("url") or ""),
                            local,
                            expected_sha,
                            expected_size,
                            lambda done, base=downloaded[0]: overall(base + done),
                            mirrors=item.get("mirrors") or [],
                        )
                    downloaded[0] += expected_size
                    overall(downloaded[0])
                    downloaded_here.append((local, item))
                for local, item in downloaded_here:
                    target = os.path.join(self.assets_root, str(item["relative_path"]))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    os.replace(local, target)
                    marker_files.append({
                        "name": str(item["name"]),
                        "path": str(item["relative_path"]),
                        "sha256": str(item.get("sha256") or ""),
                        "size": int(os.path.getsize(target)),
                    })
            if archive_remove:
                try:
                    if os.path.isfile(archive_remove):
                        os.remove(archive_remove)
                except OSError:
                    pass
            marker = {
                "component_id": component_id,
                "version": str(component.get("version") or ""),
                "family": str(component.get("family") or ""),
                "files": marker_files,
                "size": total_size,
                "installed_at": time.time(),
            }
            marker_path = self._marker_path(component_id)
            temp_marker = marker_path + ".tmp"
            with open(temp_marker, "w", encoding="utf-8") as handle:
                json.dump(marker, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(temp_marker, marker_path)
            return marker
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    # --------------------------------------------------------------- remove
    def remove(self, component_id: str) -> Dict[str, Any]:
        component = self.catalog_component(component_id)
        if self.busy_check and self.busy_check():
            raise ComponentError("C'e' un job attivo: attendi o annullalo prima di rimuovere i pesi", "component_busy")
        with self._lock:
            task = self._tasks.get(component_id)
            if task and task.get("state") in ("queued", "downloading", "verifying"):
                raise ComponentError("Download in corso per questo componente", "component_busy")
        marker = self._read_marker(component_id)
        removed = 0
        freed = 0
        if component.get("tree") and marker:
            for rel in marker.get("paths") or []:
                try:
                    target = self._component_target(component, str(rel))
                    if os.path.isdir(target):
                        freed += sum(os.path.getsize(os.path.join(b, n)) for b, _d, ns in os.walk(target) for n in ns)
                        shutil.rmtree(target)
                        removed += 1
                except OSError:
                    pass
        elif marker:
            for entry in marker.get("files") or []:
                try:
                    relative = str(entry.get("path") or "")
                    target = os.path.normpath(os.path.join(self.assets_root, relative))
                    root = os.path.normpath(self.assets_root)
                    if os.path.commonpath([root, target]) != root:
                        continue
                    if os.path.isfile(target):
                        size = os.path.getsize(target)
                        os.remove(target)
                        freed += size
                        removed += 1
                    parent = os.path.dirname(target)
                    if os.path.isdir(parent) and not os.listdir(parent):
                        os.rmdir(parent)
                except OSError:
                    continue
        try:
            marker_path = self._marker_path(component_id)
            if os.path.isfile(marker_path):
                os.remove(marker_path)
        except OSError:
            pass
        with self._lock:
            self._tasks.pop(component_id, None)
        self.logger.info("componente rimosso %s (%d file, %.1f MB)", component_id, removed, freed / 1048576.0)
        result = self.status(component_id)
        result["removed_files"] = removed
        result["freed_bytes"] = freed
        return result
