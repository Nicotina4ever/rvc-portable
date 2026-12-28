"""Integrazione RVC 3.12: probe, factory e worker command."""

from __future__ import annotations

import os

from app.core import engine_rvc
from app.paths import AppPaths


def _make_paths(tmp_path):
    paths = AppPaths(app_root=str(tmp_path), data_dir=str(tmp_path / "data"), portable=True)
    paths.ensure()
    os.makedirs(os.path.join(paths.app_root, "app", "rvc312", "infer"), exist_ok=True)
    os.makedirs(paths.models_cache_dir, exist_ok=True)
    worker = os.path.join(paths.app_root, "app", "rvc312", "worker.py")
    init = os.path.join(paths.app_root, "app", "rvc312", "infer", "__init__.py")
    open(worker, "w", encoding="utf-8").write("# worker\n")
    open(init, "w", encoding="utf-8").write("")
    return paths, worker


def test_probe_rvc312_does_not_require_rvc_python(tmp_path):
    paths, _worker = _make_paths(tmp_path)
    fake_python = str(tmp_path / "python312.exe")
    open(fake_python, "w", encoding="utf-8").write("")
    info = engine_rvc._inspect_runtime312(fake_python, paths)
    assert info["python_exists"] is True
    assert info["engine_ok"] is True
    assert info["base_models_ok"] is True
    assert info["runtime_kind"] == "rvc312"


def test_factory_selects_rvc312_with_env(tmp_path, monkeypatch):
    paths, worker = _make_paths(tmp_path)
    fake_python = str(tmp_path / "python312.exe")
    open(fake_python, "w", encoding="utf-8").write("")
    monkeypatch.setenv("RVC_ENGINE", "312")
    monkeypatch.setenv("RVC_RUNTIME312", fake_python)
    captured = {}

    class DummyEngine:
        def __init__(self, *args, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(engine_rvc, "RvcEngine", DummyEngine)
    engine = engine_rvc.create_engine(paths)
    assert isinstance(engine, DummyEngine)
    assert captured["runtime_kind"] == "rvc312"
    assert captured["python_executable"] == fake_python
    command = captured["worker_command"]
    assert command[:4] == [fake_python, "-X", "utf8", "-B"]
    assert command[4] == worker


def test_factory_rvc312_missing_runtime_returns_null(tmp_path, monkeypatch):
    monkeypatch.setenv("RVC_ENGINE", "312")
    monkeypatch.setenv("RVC_RUNTIME312", str(tmp_path / "missing-python.exe"))
    paths = AppPaths(app_root=str(tmp_path), data_dir=str(tmp_path / "data"), portable=True)
    paths.ensure()
    engine = engine_rvc.create_engine(paths)
    assert engine.name == "null"
