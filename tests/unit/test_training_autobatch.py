"""Batch automatico in base alla VRAM."""

from __future__ import annotations

from app.training.manager import TrainingService
from app.training.presets import suggest_batch_size


def test_suggest_batch_by_vram_and_preset():
    assert suggest_batch_size(8.0, "veloce") == 8
    assert suggest_batch_size(8.0, "bilanciato") == 6
    assert suggest_batch_size(8.0, "qualita") == 4
    assert suggest_batch_size(4.0, "bilanciato") == 2
    assert suggest_batch_size(6.0, "bilanciato") == 4
    assert suggest_batch_size(16.0, "bilanciato") == 12
    assert suggest_batch_size(24.0, "veloce") == 24
    assert suggest_batch_size(24.0, "qualita") == 12
    assert suggest_batch_size(0.0, "veloce", gpu_available=False) == 2


def test_resolve_settings_auto_batch_and_manual_override(paths, manager):
    service = TrainingService(paths, manager)
    defaults = manager.settings.training.dict()
    preset = {"id": "bilanciato", "epochs": 250, "batch_size": 6, "save_every": 20}
    auto = service._resolve_settings(defaults, preset, {"auto_batch": True}, vram_gb=16.0, gpu_available=True)
    assert auto["batch_size"] == 12
    assert auto["auto_batch"] is True
    manual = service._resolve_settings(defaults, preset, {"auto_batch": False, "batch_size": 5}, vram_gb=16.0, gpu_available=True)
    assert manual["batch_size"] == 5
    assert manual["auto_batch"] is False
