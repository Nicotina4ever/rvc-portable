"""Guardie macOS/POSIX: pin con wheel pronte, script del bundle e workflow presenti."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _pins(name: str) -> list:
    lines = (ROOT / "requirements" / name).read_text(encoding="utf-8").splitlines()
    return [line.split("#", 1)[0].strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]


def test_posix_pins_use_prebuilt_wheels():
    base = _pins("base.txt")
    engine = _pins("engine-posix.txt")
    assert "av==12.3.0" in base
    assert "av==12.3.0" in engine
    assert "av==10.0.0" not in base and "av==10.0.0" not in engine
    assert "soundfile==0.13.1" in base
    assert "ffmpeg-python==0.2.0" in engine
    # tensorboardX 2.6.1 vuole protobuf>=4.22.3, in conflitto con il pin 3.20.3
    assert "tensorboardX==2.6" in engine
    assert "tensorboardX==2.6.1" not in engine


def test_macos_bundle_script_and_workflow():
    script = ROOT / "tools" / "build_macos_bundle.sh"
    workflow = ROOT / ".github" / "workflows" / "macos-bundle.yml"
    assert script.is_file() and workflow.is_file()
    text = script.read_text(encoding="utf-8")
    assert "python-build-standalone" in text
    assert "--no-build-isolation" in text
    assert "RVC Portable.app" in text
    yml = workflow.read_text(encoding="utf-8")
    assert "macos-15" in yml and "macos-15-intel" in yml
    assert "gh release upload" in yml
