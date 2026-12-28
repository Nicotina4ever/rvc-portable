"""Adapter dei motori TTS: capacità dichiarate, nessun ramo fisso nelle viste."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class EngineCapabilities:
    engine_id: str
    variant_id: str
    label: str
    component_id: str
    requires_clone_audio: bool = False
    requires_ref_text: bool = False
    supports_instruct: bool = False
    requires_instruction: bool = False
    supports_rolling_context: bool = False
    supports_inline_tags: bool = False
    languages: List[str] = field(default_factory=lambda: ["Italian", "English"])
    speakers: List[str] = field(default_factory=list)
    output_sr: int = 24000
    max_chars: int = 600
    description: str = ""
    license: str = ""
    license_status: str = "review"
    devices: List[str] = field(default_factory=lambda: ["cuda", "cpu"])
    min_vram_gb: float = 0.0
    recommended_vram_gb: float = 0.0
    size_gb: float = 0.0
    profile: str = "A"
    profile_note: str = ""
    downloadable: bool = True
    worker: str = "qwen_worker.py"
    runtime: str = "legacy"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine_id": self.engine_id,
            "variant_id": self.variant_id,
            "label": self.label,
            "component_id": self.component_id,
            "requires_clone_audio": self.requires_clone_audio,
            "requires_ref_text": self.requires_ref_text,
            "supports_instruct": self.supports_instruct,
            "requires_instruction": self.requires_instruction,
            "supports_rolling_context": self.supports_rolling_context,
            "supports_inline_tags": self.supports_inline_tags,
            "languages": list(self.languages),
            "speakers": list(self.speakers),
            "output_sr": self.output_sr,
            "max_chars": self.max_chars,
            "description": self.description,
            "license": self.license,
            "license_status": self.license_status,
            "devices": list(self.devices),
            "min_vram_gb": self.min_vram_gb,
            "recommended_vram_gb": self.recommended_vram_gb,
            "size_gb": self.size_gb,
            "profile": self.profile,
            "profile_note": self.profile_note,
            "downloadable": self.downloadable,
            "worker": self.worker,
            "runtime": self.runtime,
        }


class TtsEngineAdapter:
    id = ""
    protocol_version = 1

    def capabilities(self) -> List[EngineCapabilities]:
        return []

    def variant(self, variant_id: str) -> EngineCapabilities:
        for item in self.capabilities():
            if item.variant_id == variant_id:
                return item
        raise KeyError("variante TTS sconosciuta: %s" % variant_id)


class Qwen3TtsAdapter(TtsEngineAdapter):
    id = "qwen3-tts"

    _VARIANTS = [
        EngineCapabilities(
            engine_id="qwen3-tts",
            variant_id="qwen3-tts-1.7b-base",
            label="Qwen3-TTS 1.7B Base (clonazione e continuità)",
            component_id="qwen3-tts-base-1.7b",
            requires_clone_audio=True,
            requires_ref_text=True,
            supports_instruct=False,
            supports_rolling_context=True,
            description="Clona la voce dal riferimento e mantiene la prosodia tra chunk. Nessun instruct.",
            license="Apache-2.0", license_status="verified",
            devices=["cuda", "cpu"], min_vram_gb=6.0, recommended_vram_gb=8.0,
            size_gb=4.54, profile="A",
            profile_note="Profilo A: GPU 8 GB; in CPU possibile ma lento.",
        ),
        EngineCapabilities(
            engine_id="qwen3-tts",
            variant_id="qwen3-tts-1.7b-customvoice",
            label="Qwen3-TTS 1.7B CustomVoice (istruzioni di stile)",
            component_id="qwen3-tts-customvoice-1.7b",
            requires_clone_audio=False,
            supports_instruct=True,
            speakers=["Vivian", "Serena", "Uncle_Fu", "Dylan", "Eric", "Ryan", "Aiden", "Ono_Anna", "Sohee"],
            description="Voci pronte con istruzioni di stile; nessun riferimento da registrare.",
            license="Apache-2.0", license_status="verified",
            devices=["cuda", "cpu"], min_vram_gb=6.0, recommended_vram_gb=8.0,
            size_gb=4.52, profile="A",
        ),
        EngineCapabilities(
            engine_id="qwen3-tts",
            variant_id="qwen3-tts-1.7b-voicedesign",
            label="Qwen3-TTS 1.7B VoiceDesign (descrive la voce)",
            component_id="qwen3-tts-voicedesign-1.7b",
            requires_clone_audio=False,
            supports_instruct=True,
            requires_instruction=True,
            description="Crea la voce da una descrizione; la descrizione fa da instruct.",
            license="Apache-2.0", license_status="verified",
            devices=["cuda", "cpu"], min_vram_gb=6.0, recommended_vram_gb=8.0,
            size_gb=4.52, profile="A",
        ),
    ]

    def capabilities(self) -> List[EngineCapabilities]:
        return list(self._VARIANTS)


class ChatterboxAdapter(TtsEngineAdapter):
    id = "chatterbox"

    _VARIANTS = [
        EngineCapabilities(
            engine_id="chatterbox",
            variant_id="chatterbox-multilingual",
            label="Chatterbox Multilingual (clonazione, tag ed emozioni)",
            component_id="chatterbox-multilingual",
            requires_clone_audio=True,
            supports_inline_tags=True,
            supports_rolling_context=True,
            output_sr=24000,
            max_chars=500,
            description=(
                "Clona la voce da un riferimento audio e supporta tag/emozioni; 23 lingue. "
                "Caricato offline dal componente locale."
            ),
            license="MIT", license_status="verified",
            devices=["cuda", "cpu"], min_vram_gb=3.5, recommended_vram_gb=6.0,
            size_gb=3.21, profile="A",
            profile_note="Profilo A: GPU consigliata; in CPU possibile ma lento.",
            worker="chatterbox_worker.py", runtime="sidecar312",
        ),
    ]

    def capabilities(self) -> List[EngineCapabilities]:
        return list(self._VARIANTS)


class Audio8Adapter(TtsEngineAdapter):
    id = "audio8"

    _VARIANTS = [
        EngineCapabilities(
            engine_id="audio8",
            variant_id="audio8-realistic-air-0.6b",
            label="Audio8 Realistic-Air 0.6B (clonazione, 44.1 kHz)",
            component_id="audio8-realistic-air",
            requires_clone_audio=False,
            supports_rolling_context=True,
            output_sr=44100,
            max_chars=400,
            description=(
                "TTS realistico con clonazione opzionale dal riferimento (trascrizione obbligatoria); "
                "codec interno a 44.1 kHz."
            ),
            license="Apache-2.0", license_status="verified",
            devices=["cuda", "cpu"], min_vram_gb=1.5, recommended_vram_gb=3.0,
            size_gb=2.57, profile="A",
            profile_note="Profilo A: GPU consigliata per la qualità; in CPU possibile ma lento.",
            worker="audio8_worker.py", runtime="sidecar312",
        ),
    ]

    def capabilities(self) -> List[EngineCapabilities]:
        return list(self._VARIANTS)


class Lfm3AudioAdapter(TtsEngineAdapter):
    id = "lfm3-audio"

    _VARIANTS = [
        EngineCapabilities(
            engine_id="lfm3-audio",
            variant_id="lfm3-audio-2b-tts",
            label="LFM3-Audio 2B TTS (voci maschile/femminile)",
            component_id="lfm3-audio-2b-q8",
            requires_clone_audio=False,
            supports_rolling_context=False,
            output_sr=24000,
            max_chars=600,
            description=(
                "Sintesi via llama-tts (GGUF Q8); 18 lingue tra cui italiano. "
                "Riusa il componente QA: nessun download aggiuntivo. Cloning non garantito per questo modello."
            ),
            license="LFM Open License v1.0", license_status="review",
            devices=["cuda", "cpu"], min_vram_gb=0.0, recommended_vram_gb=0.0,
            size_gb=2.15, profile="B",
            profile_note="Profilo B: gira anche solo su CPU (-ngl 0); override con RVC_LFM_NGL.",
            worker="lfm_tts_worker.py", runtime="legacy",
        ),
    ]

    def capabilities(self) -> List[EngineCapabilities]:
        return list(self._VARIANTS)


ADAPTERS = {
    Qwen3TtsAdapter.id: Qwen3TtsAdapter(),
    ChatterboxAdapter.id: ChatterboxAdapter(),
    Audio8Adapter.id: Audio8Adapter(),
    Lfm3AudioAdapter.id: Lfm3AudioAdapter(),
}


def adapter_for(engine_id: str = "qwen3-tts") -> TtsEngineAdapter:
    adapter = ADAPTERS.get(str(engine_id or "qwen3-tts"))
    if adapter is None:
        raise KeyError("motore TTS sconosciuto: %s" % engine_id)
    return adapter


def find_caps(variant_id: str) -> EngineCapabilities:
    """Risolve una variante a prescindere dall'adapter che la possiede."""
    for adapter in ADAPTERS.values():
        try:
            return adapter.variant(variant_id)
        except KeyError:
            continue
    raise KeyError("variante TTS sconosciuta: %s" % variant_id)


def capabilities_list(engine_id: str = "qwen3-tts") -> List[Dict[str, Any]]:
    return [item.to_dict() for item in adapter_for(engine_id).capabilities()]


def all_capabilities() -> List[Dict[str, Any]]:
    return [item.to_dict() for adapter in ADAPTERS.values() for item in adapter.capabilities()]


def recommend_variants(vram_gb: float = 0.0, ram_gb: float = 0.0, wants_tags: bool = False) -> List[str]:
    """Suggerisce varianti in base a VRAM/RAM dichiarate; non avvia nulla."""
    vram = float(vram_gb or 0.0)
    ram = float(ram_gb or 0.0)
    items: List[str] = []
    if vram >= 8.0 or (vram == 0.0 and ram >= 16.0):
        items.append("qwen3-tts-1.7b-base")
        if wants_tags:
            items.append("chatterbox-multilingual")
    if 2.0 <= vram < 8.0:
        items.append("audio8-realistic-air-0.6b")
    if vram < 4.0 or (vram == 0.0 and ram < 16.0):
        items.append("lfm3-audio-2b-tts")
        items.append("qwen3-tts-1.7b-base")
    unique: List[str] = []
    for item in items:
        if item not in unique:
            unique.append(item)
    return unique
