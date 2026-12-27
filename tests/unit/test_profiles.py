"""Profili hardware: soglie A/B e parametri RVC."""

from __future__ import annotations

from app.tts import profiles


def test_profile_a_gpu(monkeypatch):
    monkeypatch.setattr(profiles, "_vram_gb", lambda: 8.0)
    monkeypatch.setattr(profiles, "_ram_gb", lambda: 32.0)
    hw = profiles.detect_hardware()
    assert hw["profile"] == "A"
    assert hw["rvc"]["index_rate"] == 0.50
    assert hw["rvc"]["transpose"] == 0


def test_profile_b_cpu(monkeypatch):
    monkeypatch.setattr(profiles, "_vram_gb", lambda: 0.0)
    monkeypatch.setattr(profiles, "_ram_gb", lambda: 8.0)
    hw = profiles.detect_hardware()
    assert hw["profile"] == "B"
    assert hw["rvc"]["index_rate"] == 0.45
    assert hw["chatterbox"] is False


def test_forced_profile_env_and_lfm_gpu(monkeypatch):
    monkeypatch.setenv("RVC_TTS_PROFILE", "B")
    hw = profiles.detect_hardware()
    assert hw["profile"] == "B" and hw["lfm_gpu"] is False
    monkeypatch.setenv("RVC_TTS_PROFILE", "A")
    hw = profiles.detect_hardware()
    assert hw["profile"] == "A" and hw["lfm_gpu"] is True
    monkeypatch.delenv("RVC_QA_GPU", raising=False)
    assert profiles.qa_use_gpu() is True
    monkeypatch.setenv("RVC_QA_GPU", "0")
    assert profiles.qa_use_gpu() is False
