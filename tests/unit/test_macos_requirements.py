"""Guardie runtime unificato: requirements con wheel pronte e bundle macOS 3.12."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _pins(name: str) -> list:
    lines = (ROOT / "requirements" / name).read_text(encoding="utf-8").splitlines()
    return [line.split("#", 1)[0].strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]


def test_unified_requirements():
    base = _pins("base.txt")
    runtime = _pins("runtime.txt")
    extras = _pins("extras.txt")
    training = _pins("training.txt")
    assert "av==15.1.0" in base
    assert "numpy==1.26.4" in base
    assert "soundfile==0.13.1" in base
    assert "torch==2.7.1" in runtime
    assert "transformers==4.57.3" in runtime
    assert "accelerate==1.12.0" in runtime
    assert "torchfcpe==0.0.4" in runtime
    assert "chatterbox-tts==0.1.3" in extras
    assert "qwen-tts==0.1.1" in extras
    assert "matplotlib==3.11.2" in training
    assert "scikit-learn==1.10.0" in runtime
    assert "matplotlib==3.11.2" not in runtime
    assert not (ROOT / "requirements" / "engine-posix.txt").exists()
    assert not (ROOT / "requirements" / "engine-windows.txt").exists()


def test_macos_bundle_script_and_workflow():
    script = ROOT / "tools" / "build_macos_bundle.sh"
    workflow = ROOT / ".github" / "workflows" / "macos-bundle.yml"
    assert script.is_file() and workflow.is_file()
    text = script.read_text(encoding="utf-8")
    assert "python-build-standalone" in text
    assert "20261215" in text
    assert "requirements/runtime.txt" in text
    assert "requirements/training.txt" in text
    assert "Python 3.12" in text
    assert "RVC Portable.app" in text
    yml = workflow.read_text(encoding="utf-8")
    assert "runs-on: macos-15" in yml
    assert "gh release upload" in yml
