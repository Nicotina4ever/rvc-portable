"""Spazio liberabile nella cartella del progetto."""

from __future__ import annotations

import os

from app import storage


def _write(path, data=b"x" * 1024):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


def test_report_and_clean_temp_keeps_models_and_user_models(paths, manager):
    _write(os.path.join(paths.tmp_dir, "a.tmp"), b"a" * 4096)
    _write(os.path.join(paths.models_cache_dir, ".downloads", "pack.part"), b"b" * 2048)
    _write(os.path.join(paths.models_cache_dir, "training", "keep.pth"), b"k" * 1024)
    _write(os.path.join(paths.models_dir, "keep.pth"), b"m" * 1024)
    data = storage.report(paths)
    items = {item["id"]: item for item in data["items"]}
    assert items["temp"]["bytes"] >= 4096
    assert items["models_cache"]["bytes"] >= 2048
    result = storage.clean(paths, ["temp", "models_cache"])
    assert result["freed_bytes"] >= 6144
    assert not os.path.exists(os.path.join(paths.tmp_dir, "a.tmp"))
    assert not os.path.exists(os.path.join(paths.models_cache_dir, ".downloads", "pack.part"))
    assert os.path.isfile(os.path.join(paths.models_cache_dir, "training", "keep.pth"))
    assert os.path.isfile(os.path.join(paths.models_dir, "keep.pth"))
