"""Anteprima continua: ordine, pausa, fallback raw e chunk mancanti."""

from __future__ import annotations

import os
import wave

import numpy as np

from app.tts.audio import compose_project
from app.tts.projects import TtsProjectStore


def _wav(path, seconds, rate, value=0.25):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frames = int(seconds * rate)
    data = (np.ones(frames, dtype="<i2") * int(value * 32767)).tobytes()
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(data)


def test_preview_continuous_timeline(paths):
    store = TtsProjectStore(paths)
    project = store.create("Prova", "Uno. Due. Tre.", variant_id="qwen3-tts-1.7b-customvoice")
    project["tts"]["speaker"] = "Vivian"
    project = store.split(project["id"])
    pdir = store._dir(project["id"])
    _wav(os.path.join(pdir, "audio", "c1_raw.wav"), 0.5, 24000)
    _wav(os.path.join(pdir, "audio", "c1_rvc.wav"), 0.4, 48000)
    _wav(os.path.join(pdir, "audio", "c2_raw.wav"), 0.3, 24000)
    project["chunks"][0]["takes"] = [{"id": "t1", "raw_path": "audio/c1_raw.wav", "rvc_path": "audio/c1_rvc.wav"}]
    project["chunks"][0]["active_take"] = "t1"
    project["chunks"][1]["takes"] = [{"id": "t2", "raw_path": "audio/c2_raw.wav"}]
    project["chunks"][1]["active_take"] = "t2"
    project["gap_ms"] = 100
    store._save(project)

    final = compose_project(project, pdir, "final")
    assert [seg["status"] for seg in final["segments"]] == ["ready", "raw_only", "missing"]
    assert final["segments"][0]["duration_s"] == 0.4
    assert final["segments"][1]["start_s"] == 0.5  # 0.4 + 0.1 di pausa
    assert final["missing"] == ["c0003"]
    assert final["raw_fallback"] == ["c0002"]
    assert final["duration_s"] == 0.8  # 0.4 + 0.3 + pausa tra i due disponibili, niente pausa dopo il mancante
    raw = compose_project(project, pdir, "raw")
    assert [seg["status"] for seg in raw["segments"]] == ["ready", "ready", "missing"]
    assert raw["duration_s"] == 0.9

    project["chunks"][2]["status"] = "missing"
    project["chunks"] = project["chunks"][:2]
    store._save(project)
    done = compose_project(project, pdir, "final")
    assert done["missing"] == [] and done["raw_fallback"] == ["c0002"]
