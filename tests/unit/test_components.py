"""Test del catalogo componenti e dell'installazione dei pesi training."""

from __future__ import annotations

import hashlib
import io
import os
import zipfile

import pytest

from app.components import ComponentError, ComponentService
from app.training import assets


def _file(path, data: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


def _service(paths, component):
    service = ComponentService(paths)
    service.catalog = {"schema": 1, "catalog_version": "test", "components": {component["id"]: component}}
    return service


def _component(base, family="pretrained_v2", archive=False):
    data = b"weights-" + family.encode()
    name = "f0G48k.pth"
    comp = {
        "id": "training-test",
        "title": "Test",
        "kind": "training-assets",
        "version": "1.0.0",
        "required": True,
        "family": family,
        "sample_rate": 48000,
        "model_version": "v2",
        "license": "MIT",
        "files": [
            {
                "name": name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
                "url": "https://example.invalid/" + name,
            }
        ],
    }
    if archive:
        comp["archive"] = {"url": "https://example.invalid/pack.zip", "sha256": "0" * 64, "size": 1}
    return comp, data


def test_assets_mapping_is_portable():
    assert assets.component_for(48000, "v2") == "training-pretrained-v2-48k"
    assert assets.component_for(32000, "v2") == "training-pretrained-v2-32k"
    assert assets.component_for(40000, "v2") == "training-pretrained-v1-40k"
    assert assets.component_for(48000, "v1") == "training-pretrained-v1-48k"
    source = open(assets.__file__, encoding="utf-8").read()
    assert "D:\\\\AI" not in source and "K:\\\\AI" not in source


def test_files_mode_installs_and_removes(paths, monkeypatch):
    comp, data = _component(paths.training_dir)
    service = _service(paths, comp)

    def fake_download(component_id, url, destination, sha, size, progress, mirrors=None):
        _file(destination, data)
        progress(len(data))

    monkeypatch.setattr(service, "_download_file", fake_download)
    status = service.ensure_sync(comp["id"], timeout=5)
    assert status["installed"] and status["status"] == "installed"
    target = os.path.join(paths.training_dir, "assets", "pretrained_v2", "f0G48k.pth")
    assert os.path.isfile(target)
    removed = service.remove(comp["id"])
    assert removable_count(removed) == 1
    assert not os.path.exists(target)


def removable_count(result):
    return int(result.get("removed_files") or 0)


def test_archive_mode_with_safe_zip(paths, monkeypatch):
    comp, data = _component(paths.training_dir, archive=True)
    service = _service(paths, comp)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("pretrained_v2/f0G48k.pth", data)

    def fake_download(component_id, url, destination, sha, size, progress, mirrors=None):
        _file(destination, buf.getvalue())
        progress(len(buf.getvalue()))

    monkeypatch.setattr(service, "_download_file", fake_download)
    status = service.ensure_sync(comp["id"], timeout=5)
    assert status["installed"]
    assert os.path.isfile(os.path.join(paths.training_dir, "assets", "pretrained_v2", "f0G48k.pth"))


def test_hash_mismatch_is_rejected(paths, monkeypatch):
    comp, data = _component(paths.training_dir)
    comp["files"][0]["sha256"] = "f" * 64
    service = _service(paths, comp)
    service._set_task(comp["id"], state="downloading", progress=0.0, error="", downloaded=0)
    # Simula il downloader reale su un file locale: SHA errato -> ComponentError.
    src = os.path.join(paths.data_dir, "src.pth")
    _file(src, data)
    with pytest.raises(ComponentError) as exc:
        service._download_file(comp["id"], "file:///" + src.replace("\\", "/"), os.path.join(paths.data_dir, "dst.pth"), "f" * 64, len(data), lambda n: None)
    assert "SHA-256" in str(exc.value)


def test_remove_refuses_when_busy(paths, monkeypatch):
    comp, _ = _component(paths.training_dir)
    service = _service(paths, comp)
    service.busy_check = lambda: True
    with pytest.raises(ComponentError) as exc:
        service.remove(comp["id"])
    assert exc.value.code == "component_busy"


def test_catalog_contains_default_pack():
    from app.components import load_catalog

    catalog = load_catalog()
    comp = catalog["components"]["training-pretrained-v2-48k"]
    assert comp["required"] is True
    assert comp["archive"]["sha256"] and comp["archive"]["size"] > 0
    names = {item["name"] for item in comp["files"]}
    assert names == {"f0G48k.pth", "f0D48k.pth", "G48k.pth", "D48k.pth"}
