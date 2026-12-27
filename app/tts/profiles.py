"""Profili hardware TTS/RVC: A (GPU) e B (CPU), rilevati una volta."""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from typing import Any, Dict


def _ram_gb() -> float:
    try:
        if sys.platform.startswith("win"):
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return round(status.ullTotalPhys / 1073741824.0, 1)
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    return round(int(line.split()[1]) / 1048576.0, 1)
    except Exception:
        pass
    return 0.0


def _vram_gb() -> float:
    try:
        import torch

        if torch.cuda.is_available():
            return round(torch.cuda.get_device_properties(0).total_memory / 1073741824.0, 1)
    except Exception:
        pass
    try:
        completed = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
        first = (completed.stdout or "").strip().splitlines()[0]
        return round(float(first) / 1024.0, 1)
    except Exception:
        return 0.0


def detect_hardware() -> Dict[str, Any]:
    forced = os.environ.get("RVC_TTS_PROFILE", "").strip().upper()
    if forced in ("A", "B"):
        profile_id = forced
        vram = 8.0 if forced == "A" else 0.0
        ram = 32.0 if forced == "A" else 8.0
    else:
        vram = _vram_gb()
        ram = _ram_gb()
        profile_id = "A" if vram >= 6.0 and (ram == 0.0 or ram >= 16.0) else "B"
    return {
        "profile": profile_id,
        "vram_gb": vram,
        "ram_gb": ram,
        "cpu": platform.processor() or platform.machine(),
        "tta_engine": "qwen3-tts-1.7b-base",
        "lfm_model": "lfm3-audio-2b-q8" if profile_id == "A" else "lfm3-audio-2b-q4",
        "lfm_gpu": profile_id == "A",
        "chatterbox": profile_id == "A",
        "rvc": rvc_defaults(profile_id),
    }


def rvc_defaults(profile_id: str) -> Dict[str, Any]:
    return {
        "pitch": 0, "transpose": 0, "method": "rmvpe",
        "index_rate": 0.50 if profile_id == "A" else 0.45,
        "protect": 0.33, "formant": 0,
    }


def detect_profile() -> str:
    return str(detect_hardware().get("profile") or "B")


def qa_use_gpu() -> bool:
    forced = os.environ.get("RVC_QA_GPU", "").strip()
    if forced in ("0", "1"):
        return forced == "1"
    try:
        return detect_profile() == "A"
    except Exception:
        return False
