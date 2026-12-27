"""Rotte componenti."""

from __future__ import annotations


def test_components_endpoint_lists_training_pack(client, auth):
    response = client.get("/api/components", headers=auth)
    assert response.status_code == 200
    data = response.json()
    ids = {item["id"] for item in data["components"]}
    assert "training-pretrained-v2-48k" in ids
    pack = next(item for item in data["components"] if item["id"] == "training-pretrained-v2-48k")
    assert pack["required"] is True
    assert pack["size_bytes"] > 400 * 1024 * 1024


def test_storage_endpoint(client, auth):
    response = client.get("/api/storage", headers=auth)
    assert response.status_code == 200
    data = response.json()
    assert {item["id"] for item in data["items"]} == {"temp", "models_cache", "training_cache", "tts_preview"}
    cleaned = client.post("/api/storage/clean", headers=auth, json={"ids": ["temp"]})
    assert cleaned.status_code == 200
    assert "freed_bytes" in cleaned.json()


def test_tts_project_api_and_prompt(client, auth, tmp_path):
    caps = client.get("/api/tts/capabilities", headers=auth).json()
    variants = {item["variant_id"] for item in caps["engines"][0]["variants"]}
    assert "qwen3-tts-1.7b-base" in variants
    prompt = client.post(
        "/api/tts/prompt/prepare",
        headers=auth,
        json={"intent": "spot ironico veloce", "variant_id": "qwen3-tts-1.7b-customvoice"},
    ).json()
    assert prompt["instruct"].startswith("Parla in italiano")
    created = client.post(
        "/api/tts/projects",
        headers=auth,
        json={"name": "Spot", "script": "Prima frase. Seconda frase.", "variant_id": "qwen3-tts-1.7b-base"},
    ).json()["project"]
    project_id = created["id"]
    assert len(created["chunks"]) == 2
    got = client.get("/api/tts/projects/" + project_id, headers=auth).json()
    assert any("audio di clonazione" in issue for issue in got["issues"])
    ref = tmp_path / "ref.wav"
    ref.write_bytes(b"RIFFdummy")
    with_ref = client.post(
        "/api/tts/projects/%s/reference" % project_id,
        headers=auth,
        json={"audio": str(ref), "transcript": "riferimento"},
    ).json()
    assert with_ref["issues"] == []
    patched = client.patch(
        "/api/tts/projects/%s/chunks/c0001" % project_id,
        headers=auth,
        json={"tts_text": "Prima frase.", "instruction": "calmo"},
    ).json()["project"]
    assert patched["chunks"][0]["tts_text"] == "Prima frase."
    assert client.delete("/api/tts/projects/" + project_id, headers=auth).json()["deleted"] is True
