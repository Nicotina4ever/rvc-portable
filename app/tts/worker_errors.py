"""Errori del worker TTS."""

from __future__ import annotations


class WorkerError(RuntimeError):
    def __init__(self, message: str, code: str = "tts_worker_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code
