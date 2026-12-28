"""Registro motori: capacità dichiarate, licenze e raccomandazione hardware."""

from __future__ import annotations

from app.tts.engines import all_capabilities, find_caps, recommend_variants


def test_registry_declares_license_device_and_hardware():
    items = {item["variant_id"]: item for item in all_capabilities()}
    assert "qwen3-tts-1.7b-base" in items
    base = items["qwen3-tts-1.7b-base"]
    assert base["license_status"] == "verified"
    assert "cuda" in base["devices"] and "cpu" in base["devices"]
    assert base["description"] and base["recommended_vram_gb"] > 0
    assert "qwen3-tts-0.6b-base" not in items
    chatterbox = items["chatterbox-multilingual"]
    assert chatterbox["supports_inline_tags"] is True
    assert chatterbox["downloadable"] is True
    assert chatterbox["license_status"] == "verified"
    assert chatterbox["worker"] == "chatterbox_worker.py"
    assert chatterbox["runtime"] == "sidecar312"


def test_all_capabilities_lists_optional_engines():
    items = {item["variant_id"]: item for item in all_capabilities()}
    assert items["audio8-realistic-air-0.6b"]["engine_id"] == "audio8"
    assert items["audio8-realistic-air-0.6b"]["runtime"] == "sidecar312"
    assert items["audio8-realistic-air-0.6b"]["output_sr"] == 44100
    assert items["lfm3-audio-2b-tts"]["engine_id"] == "lfm3-audio"
    assert items["lfm3-audio-2b-tts"]["component_id"] == "lfm3-audio-2b-q8"
    assert find_caps("chatterbox-multilingual").engine_id == "chatterbox"
    assert find_caps("lfm3-audio-2b-tts").worker == "lfm_tts_worker.py"


def test_recommend_variants_by_hardware():
    assert "qwen3-tts-1.7b-base" in recommend_variants(8, 32)
    assert "qwen3-tts-1.7b-base" in recommend_variants(0, 8)
    assert "qwen3-tts-0.6b-base" not in recommend_variants(0, 8)
    assert "chatterbox-multilingual" in recommend_variants(8, 32, wants_tags=True)
    assert "chatterbox-multilingual" not in recommend_variants(0, 8)
    assert "audio8-realistic-air-0.6b" in recommend_variants(6, 32)
    assert "lfm3-audio-2b-tts" in recommend_variants(0, 8)
    assert "lfm3-audio-2b-tts" not in recommend_variants(8, 32)
