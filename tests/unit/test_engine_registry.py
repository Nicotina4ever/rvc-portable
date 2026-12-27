"""Registro motori: capacità dichiarate, licenze e raccomandazione hardware."""

from __future__ import annotations

from app.tts.engines import capabilities_list, recommend_variants


def test_registry_declares_license_device_and_hardware():
    items = {item["variant_id"]: item for item in capabilities_list()}
    assert "qwen3-tts-1.7b-base" in items
    base = items["qwen3-tts-1.7b-base"]
    assert base["license_status"] == "verified"
    assert "cuda" in base["devices"] and "cpu" in base["devices"]
    assert base["description"] and base["recommended_vram_gb"] > 0
    assert "qwen3-tts-0.6b-base" not in items
    chatterbox = items["chatterbox-multilingual"]
    assert chatterbox["supports_inline_tags"] is True
    assert chatterbox["downloadable"] is False
    assert chatterbox["license_status"] == "info"


def test_recommend_variants_by_hardware():
    assert "qwen3-tts-1.7b-base" in recommend_variants(8, 32)
    assert "qwen3-tts-1.7b-base" in recommend_variants(0, 8)
    assert "qwen3-tts-0.6b-base" not in recommend_variants(0, 8)
    assert "chatterbox-multilingual" in recommend_variants(8, 32, wants_tags=True)
    assert "chatterbox-multilingual" not in recommend_variants(0, 8)
