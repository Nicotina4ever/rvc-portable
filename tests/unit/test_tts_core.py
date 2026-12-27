"""Test del nucleo TTS: capacità, prompt, chunker, progetti, WER."""

from __future__ import annotations

import os

import pytest

from app.tts.engines import capabilities_list
from app.tts.projects import TtsProjectError, TtsProjectStore
from app.tts.prompt import prepare_prompt
from app.tts.text import split_script, word_error_rate


def test_capabilities_declare_clone_and_instruct():
    caps = {item["variant_id"]: item for item in capabilities_list()}
    base = caps["qwen3-tts-1.7b-base"]
    assert base["requires_clone_audio"] and base["requires_ref_text"]
    assert base["supports_instruct"] is False
    assert base["supports_rolling_context"] is True
    custom = caps["qwen3-tts-1.7b-customvoice"]
    assert custom["supports_instruct"] is True
    assert custom["requires_clone_audio"] is False
    assert "Vivian" in custom["speakers"]


def test_prompt_base_refuses_instruct_and_custom_builds_it():
    base = prepare_prompt("spot ironico veloce", "qwen3-tts-1.7b-base")
    assert base["instruct"] == ""
    assert any("non accetta" in warning for warning in base["warnings"])
    custom = prepare_prompt("spot ironico, ritmo veloce, finale con risata", "qwen3-tts-1.7b-customvoice")
    assert custom["instruct"].startswith("Parla in italiano")
    assert "ironic" in custom["instruct"]
    assert "veloce" in custom["instruct"]
    assert custom["warnings"] == []


def test_prompt_flags_inline_tags_and_strips_only_on_request():
    result = prepare_prompt("voce calma", "qwen3-tts-1.7b-customvoice", text="Ciao [laugh] a tutti", strip_tags=True)
    assert result["tags_detected"] == ["laugh"]
    assert any("Tag inline" in warning for warning in result["warnings"])
    assert "[laugh]" not in result["text_clean"]
    untouched = prepare_prompt("voce calma", "qwen3-tts-1.7b-customvoice", text="Ciao [laugh] a tutti")
    assert untouched["text_clean"] == "Ciao [laugh] a tutti"


def test_split_script_keeps_abbreviations_and_limits_length():
    script = "Il Sig. Rossi parla con il Dott. Bianchi. Poi esce. " + "parola " * 70
    chunks = split_script(script, max_chars=120)
    assert len(chunks) >= 3
    assert all(len(chunk) <= 130 for chunk in chunks)
    assert chunks[0].startswith("Il Sig. Rossi parla con il Dott. Bianchi.")
    assert "".join(" " + chunk for chunk in chunks).split() == script.split()


def test_wer_normalization_and_diff():
    result = word_error_rate("Buongiorno a tutti, è una prova.", "buongiorno a tutti e una prova")
    assert result["reference_words"] == 6
    assert result["wer"] == 0.0
    changed = word_error_rate("uno due tre", "uno quattro tre")
    assert changed["errors"] == 1
    assert any(op["op"] == "replace" for op in changed["ops"])


def test_project_reference_required_for_base(paths, tmp_path):
    store = TtsProjectStore(paths)
    project = store.create("Spot", "Prima frase. Seconda frase.", variant_id="qwen3-tts-1.7b-base")
    project = store.split(project["id"])
    assert len(project["chunks"]) == 2
    errors = store.validate_settings(project)
    assert any("audio di clonazione" in item for item in errors)
    ref = tmp_path / "ref.wav"
    ref.write_bytes(b"RIFFdummy")
    project = store.set_reference(project["id"], str(ref), "testo di riferimento")
    assert os.path.isfile(os.path.join(store._dir(project["id"]), "ref", "voice_ref.wav"))
    assert store.validate_settings(project) == []
    updated = store.update_chunk(project["id"], "c0001", {"tts_text": "Prima frase.", "instruction": "tono calmo"})
    assert updated["chunks"][0]["tts_text"] == "Prima frase."
    assert any(item["id"] == project["id"] for item in store.list())
    assert store.delete(project["id"]) is True
    with pytest.raises(TtsProjectError):
        store.get(project["id"])


def test_customvoice_does_not_require_clone_audio(paths):
    store = TtsProjectStore(paths)
    project = store.create("Spot", "Ciao.", variant_id="qwen3-tts-1.7b-customvoice")
    project["tts"]["speaker"] = "Vivian"
    assert store.validate_settings(project) == []
    project["tts"]["speaker"] = "NonEsiste"
    assert any("non valida" in item for item in store.validate_settings(project))
