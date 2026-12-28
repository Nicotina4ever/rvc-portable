"""Test degli strumenti di pulizia progetto e residui esterni."""

from __future__ import annotations

from pathlib import Path

from tools import cleanup_project as cleanup


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(cleanup, "ROOT", str(tmp_path))
    monkeypatch.setattr(cleanup, "QUARANTINE", str(tmp_path / "da_eliminare"))
    monkeypatch.setattr(cleanup, "CANDIDATES", [("test-artifacts", "data/tmp")])


def test_purge_removes_project_artifacts(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    target = tmp_path / "data" / "tmp"
    target.mkdir(parents=True)
    (target / "prova.txt").write_text("x", encoding="utf-8")
    assert cleanup.main(["--apply", "--purge"]) == 0
    assert not target.exists()


def test_quarantine_moves_project_artifacts(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    target = tmp_path / "data" / "tmp"
    target.mkdir(parents=True)
    (target / "prova.txt").write_text("x", encoding="utf-8")
    assert cleanup.main(["--apply"]) == 0
    assert not target.exists()
    assert Path(cleanup.QUARANTINE, "test-artifacts", "tmp", "prova.txt").is_file()


def test_clean_external_removes_only_temp_pytest(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    pytest_temp = tmp_path / "pytest-of-Nicola"
    pytest_temp.mkdir()
    (pytest_temp / "session").write_text("x", encoding="utf-8")
    monkeypatch.setattr(
        cleanup, "external_items", lambda: [("temp-pytest", str(pytest_temp), 1)]
    )
    assert cleanup.main(["--apply", "--clean-external"]) == 0
    assert not pytest_temp.exists()
