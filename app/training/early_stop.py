"""Rilevamento overtraining sul trend delle loss (portato da ultimate-rvc).

Regole:
- generatore: si ferma se non migliora di ``min_delta`` per ``patience`` epoche;
- discriminatore: si ferma se non migliora di ``min_delta`` per ``2 * patience`` epoche;
- un miglioramento azzera il contatore corrispondente.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

INF = float("inf")


@dataclass
class TrackerState:
    epoch: int = 0
    best_g: float = INF
    best_g_epoch: int = 0
    best_d: float = INF
    best_d_epoch: int = 0
    streak_g: int = 0
    streak_d: int = 0


class OvertrainTracker:
    def __init__(self, patience: int = 50, min_delta: float = 0.004) -> None:
        self.patience = max(1, int(patience))
        self.min_delta = max(0.0, float(min_delta))
        self.state = TrackerState()

    def update(self, epoch: int, gen_loss: float, disc_loss: float) -> Dict[str, Any]:
        epoch = int(epoch)
        gen_loss = float(gen_loss)
        disc_loss = float(disc_loss)
        state = self.state
        state.epoch = epoch

        new_best_g = False
        if gen_loss < state.best_g - self.min_delta:
            state.best_g = gen_loss
            state.best_g_epoch = epoch
            state.streak_g = 0
            new_best_g = True
        else:
            state.streak_g += 1

        if disc_loss < state.best_d - self.min_delta:
            state.best_d = disc_loss
            state.best_d_epoch = epoch
            state.streak_d = 0
        else:
            state.streak_d += 1

        stop_gen = state.streak_g >= self.patience
        stop_disc = state.streak_d >= self.patience * 2
        reason = ""
        if stop_gen:
            reason = "generator"
        elif stop_disc:
            reason = "discriminator"
        remaining_g = max(self.patience - state.streak_g, 0)
        remaining_d = max(self.patience * 2 - state.streak_d, 0)
        return {
            "epoch": epoch,
            "gen_loss": gen_loss,
            "disc_loss": disc_loss,
            "best_g": state.best_g,
            "best_g_epoch": state.best_g_epoch,
            "best_d": state.best_d,
            "best_d_epoch": state.best_d_epoch,
            "streak_g": state.streak_g,
            "streak_d": state.streak_d,
            "remaining_g": remaining_g,
            "remaining_d": remaining_d,
            "new_best_g": new_best_g,
            "stop": bool(reason),
            "reason": reason,
        }

    def to_dict(self) -> Dict[str, Any]:
        state = self.state
        return {
            "patience": self.patience,
            "min_delta": self.min_delta,
            "epoch": state.epoch,
            "best_g": state.best_g if state.best_g != INF else None,
            "best_g_epoch": state.best_g_epoch,
            "best_d": state.best_d if state.best_d != INF else None,
            "best_d_epoch": state.best_d_epoch,
            "streak_g": state.streak_g,
            "streak_d": state.streak_d,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "OvertrainTracker":
        data = data if isinstance(data, dict) else {}
        patience = int(data.get("patience") or 50)
        min_delta = float(data.get("min_delta") or 0.004)
        tracker = cls(patience=patience, min_delta=min_delta)
        state = tracker.state
        state.epoch = int(data.get("epoch") or 0)
        state.best_g = INF if data.get("best_g") is None else float(data["best_g"])
        state.best_g_epoch = int(data.get("best_g_epoch") or 0)
        state.best_d = INF if data.get("best_d") is None else float(data["best_d"])
        state.best_d_epoch = int(data.get("best_d_epoch") or 0)
        state.streak_g = int(data.get("streak_g") or 0)
        state.streak_d = int(data.get("streak_d") or 0)
        return tracker
