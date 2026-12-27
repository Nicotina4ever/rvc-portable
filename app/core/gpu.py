"""Semaforo GPU del processo: un solo lavoro pesante alla volta."""

from __future__ import annotations

import contextlib
import threading
from typing import Iterator

_lock = threading.RLock()
_owner = {"name": "", "at": 0.0}


class GpuGate:
    @contextlib.contextmanager
    def hold(self, reason: str = "") -> Iterator[None]:
        with _lock:
            _owner["name"] = reason or "gpu"
            try:
                yield
            finally:
                _owner["name"] = ""

    @property
    def owner(self) -> str:
        return str(_owner.get("name") or "")


GATE = GpuGate()
