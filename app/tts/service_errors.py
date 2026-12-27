"""Errori condivisi del modulo TTS (evita import circolari)."""

from __future__ import annotations


class TtsError(RuntimeError):
    def __init__(self, message: str, code: str = "tts_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code
