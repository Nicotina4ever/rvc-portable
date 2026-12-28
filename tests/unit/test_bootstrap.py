"""Test delle scelte di profilo e del flag --no-training del bootstrap."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tools import bootstrap


def test_torch_variant_and_index(monkeypatch):
    assert bootstrap._torch_variant("https://download.pytorch.org/whl/cpu") == "+cpu"
    assert bootstrap._torch_variant("https://download.pytorch.org/whl/cu118") == "+cu118"
    assert bootstrap._torch_variant("https://pypi.org/simple") == ""
    monkeypatch.setattr(bootstrap.sys, "platform", "win32")
    assert bootstrap._torch_index(SimpleNamespace(profile="cpu")) == "https://download.pytorch.org/whl/cpu"
    assert bootstrap._torch_index(SimpleNamespace(profile="cuda118")) == "https://download.pytorch.org/whl/cu118"
    assert bootstrap._torch_index(SimpleNamespace(profile="cuda128")) == "https://download.pytorch.org/whl/cu128"
    monkeypatch.setattr(bootstrap, "_nvidia_auto_profile", lambda: "cuda118")
    assert bootstrap._torch_index(SimpleNamespace(profile="auto")) == "https://download.pytorch.org/whl/cu118"
    monkeypatch.setattr(bootstrap, "_nvidia_auto_profile", lambda: "cuda128")
    assert bootstrap._torch_index(SimpleNamespace(profile="auto")) == "https://download.pytorch.org/whl/cu128"
    monkeypatch.setattr(bootstrap, "_nvidia_auto_profile", lambda: "cpu")
    assert bootstrap._torch_index(SimpleNamespace(profile="auto")) == "https://download.pytorch.org/whl/cpu"


def test_profile_validation(monkeypatch):
    monkeypatch.setattr(bootstrap.sys, "platform", "win32")
    with pytest.raises(SystemExit):
        bootstrap._validate_profile("mps")
    bootstrap._validate_profile("cpu")
    monkeypatch.setattr(bootstrap.sys, "platform", "darwin")
    with pytest.raises(SystemExit):
        bootstrap._validate_profile("cuda118")
    bootstrap._validate_profile("mps")


def test_install_runtime_packages_no_training(monkeypatch):
    commands = []

    def fake_run(command, env=None, check=True):
        commands.append(" ".join(command))
        return 0

    monkeypatch.setattr(bootstrap, "_run", fake_run)
    monkeypatch.setattr(bootstrap, "verify", lambda python: {"engine_ok": True})
    monkeypatch.setattr(bootstrap, "ensure_base_models", lambda python: 0)
    monkeypatch.setattr(bootstrap, "_installed_torch_version", lambda python: "")

    args = SimpleNamespace(offline=None, profile="cpu", no_training=True)
    assert bootstrap.install_runtime_packages("python", args) == 0
    assert not any("training.txt" in command for command in commands)
    assert any("runtime.txt" in command for command in commands)

    commands.clear()
    args.no_training = False
    assert bootstrap.install_runtime_packages("python", args) == 0
    assert any("training.txt" in command for command in commands)
