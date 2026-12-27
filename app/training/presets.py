"""Preset di addestramento: rendono la scelta semplice senza nascondere i parametri."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class TrainingPreset:
    id: str
    label: str
    description: str
    epochs: int
    batch_size: int
    save_every: int
    auto_stop_patience: int = 50

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


PRESETS: Dict[str, TrainingPreset] = {
    "veloce": TrainingPreset(
        id="veloce",
        label="Veloce",
        description="Test rapidi: meno epoche, batch grande. Utile per provare un dataset.",
        epochs=120,
        batch_size=8,
        save_every=20,
        auto_stop_patience=20,
    ),
    "bilanciato": TrainingPreset(
        id="bilanciato",
        label="Bilanciato",
        description="Compromesso consigliato per la maggior parte dei dataset (15-30 minuti).",
        epochs=250,
        batch_size=6,
        save_every=20,
        auto_stop_patience=50,
    ),
    "qualita": TrainingPreset(
        id="qualita",
        label="Qualita'",
        description="Piu' epoche e batch piccolo: dataset lunghi e puliti, tempi piu' alti.",
        epochs=400,
        batch_size=4,
        save_every=25,
        auto_stop_patience=60,
    ),
}

DEFAULT_PRESET = "bilanciato"


def preset_list() -> List[Dict[str, Any]]:
    return [preset.to_dict() for preset in PRESETS.values()]


def get_preset(preset_id: str) -> TrainingPreset:
    key = str(preset_id or "").strip().lower()
    return PRESETS.get(key) or PRESETS[DEFAULT_PRESET]


def suggest_batch_size(vram_gb: float, preset_id: str, gpu_available: bool = True) -> int:
    """Batch prudente in base alla VRAM e al preset (8 GB = valori del preset).

    Sotto 8 GB si scende per evitare OOM; sopra si sale fino a un tetto per preset.
    """
    base = int((PRESETS.get(str(preset_id or "").strip().lower()) or PRESETS[DEFAULT_PRESET]).batch_size)
    if not gpu_available or not vram_gb or float(vram_gb) <= 0:
        return 2
    vram = float(vram_gb)
    if vram < 5.0:
        value = 2
    elif vram < 7.0:
        value = 4
    elif vram < 9.0:
        value = base
    else:
        value = int(round(base * (vram / 8.0)))
    cap = {"veloce": 24, "bilanciato": 18, "qualita": 12}.get(
        str(preset_id or "").strip().lower(), 16
    )
    return max(1, min(cap, value))
