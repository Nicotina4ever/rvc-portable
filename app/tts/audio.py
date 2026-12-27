"""Composizione dell'anteprima continua del progetto TTS.

Un solo WAV in ordine di chunk, con pausa fissa e campionamento di progetto.
L'anteprima ``raw`` usa il take TTS; ``final`` preferisce il take RVC e segna
esplicitamente i segmenti ancora solo raw o mancanti.
"""

from __future__ import annotations

import json
import os
import time
import wave
from typing import Any, Dict, List, Optional

import numpy as np

from .projects import TtsProjectError


def _read_wav_mono(path: str) -> tuple:
    try:
        with wave.open(path, "rb") as handle:
            channels = handle.getnchannels()
            width = handle.getsampwidth()
            rate = handle.getframerate()
            frames = handle.readframes(handle.getnframes())
    except (OSError, wave.Error):
        try:
            import soundfile as sf

            data, rate = sf.read(path, dtype="float32", always_2d=True)
            return data.mean(axis=1).astype(np.float32), int(rate)
        except Exception as exc:
            raise TtsProjectError("WAV non leggibile: %s" % os.path.basename(path), "tts_audio_invalid") from exc
    if width == 2:
        data = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        data = np.frombuffer(frames, dtype="<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise TtsProjectError("Profondita' WAV non supportata", "tts_audio_invalid")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data.astype(np.float32), int(rate)


def _resample(data: np.ndarray, source_rate: int, target_rate: int) -> np.ndarray:
    if source_rate == target_rate or len(data) == 0:
        return data
    try:
        import librosa

        return librosa.resample(data, orig_sr=source_rate, target_sr=target_rate).astype(np.float32)
    except Exception:
        positions = np.linspace(0, len(data) - 1, max(1, int(round(len(data) * target_rate / float(source_rate)))))
        return np.interp(positions, np.arange(len(data)), data).astype(np.float32)


def _write_wav(path: str, data: np.ndarray, sample_rate: int) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    clipped = np.clip(data, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(tmp, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(sample_rate))
        handle.writeframes(pcm.tobytes())
    os.replace(tmp, path)


def _take_for(chunk: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    active = chunk.get("active_take")
    takes = chunk.get("takes") or []
    if isinstance(active, str):
        for take in takes:
            if take.get("id") == active:
                return take
        return None
    if isinstance(active, dict):
        return active
    return None


def _pick_path(take: Dict[str, Any], lane: str, project_dir: str) -> tuple:
    raw = str(take.get("raw_path") or take.get("path") or "")
    rvc = str(take.get("rvc_path") or "")
    if lane == "raw":
        candidate, source = raw, "raw"
    else:
        if rvc:
            candidate, source = rvc, "rvc"
        else:
            candidate, source = raw, "raw"
    if not candidate:
        return "", ""
    path = candidate if os.path.isabs(candidate) else os.path.join(project_dir, candidate)
    if not os.path.isfile(path):
        return "", ""
    return path, source


def compose_project(
    project: Dict[str, Any],
    project_dir: str,
    lane: str = "final",
    destination: Optional[str] = None,
) -> Dict[str, Any]:
    lane = "raw" if lane == "raw" else "final"
    target_sr = int(project.get("output_sr") or 48000)
    gap_ms = max(0, min(5000, int(project.get("gap_ms") or 0)))
    gap_samples = int(round(target_sr * gap_ms / 1000.0))
    pieces: List[np.ndarray] = []
    segments: List[Dict[str, Any]] = []
    cursor = 0
    missing = []
    fallback = []
    for chunk in project.get("chunks") or []:
        take = _take_for(chunk)
        path, source = _pick_path(take or {}, lane, project_dir)
        if not path:
            segments.append({
                "chunk_id": chunk.get("id"),
                "order": chunk.get("order"),
                "status": "missing",
                "source": "",
                "start_s": round(cursor / float(target_sr), 3),
                "end_s": round(cursor / float(target_sr), 3),
                "duration_s": 0.0,
            })
            missing.append(chunk.get("id"))
            continue
        if pieces and gap_samples:
            pieces.append(np.zeros(gap_samples, dtype=np.float32))
            cursor += gap_samples
        try:
            data, rate = _read_wav_mono(path)
        except TtsProjectError:
            segments.append({
                "chunk_id": chunk.get("id"),
                "order": chunk.get("order"),
                "status": "error",
                "source": source,
                "start_s": round(cursor / float(target_sr), 3),
                "end_s": round(cursor / float(target_sr), 3),
                "duration_s": 0.0,
            })
            missing.append(chunk.get("id"))
            continue
        data = _resample(data, rate, target_sr)
        start = cursor
        pieces.append(data)
        cursor += len(data)
        if lane == "final" and source == "raw":
            fallback.append(chunk.get("id"))
        segments.append({
            "chunk_id": chunk.get("id"),
            "order": chunk.get("order"),
            "status": "ready" if (lane != "final" or source == "rvc") else "raw_only",
            "source": source,
            "start_s": round(start / float(target_sr), 3),
            "end_s": round(cursor / float(target_sr), 3),
            "duration_s": round(len(data) / float(target_sr), 3),
        })
    audio = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
    target = destination
    if not target:
        target = os.path.join(project_dir, "preview", lane + ".wav")
    _write_wav(target, audio, target_sr)
    result = {
        "project_id": project.get("id"),
        "lane": lane,
        "sample_rate": target_sr,
        "duration_s": round(len(audio) / float(target_sr), 3),
        "gap_ms": gap_ms,
        "segments": segments,
        "missing": missing,
        "raw_fallback": fallback,
        "audio_path": target,
        "revision": round(time.time(), 3),
    }
    timeline_path = os.path.join(project_dir, "preview", lane + ".json")
    os.makedirs(os.path.dirname(timeline_path), exist_ok=True)
    tmp = timeline_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    os.replace(tmp, timeline_path)
    return result
