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
    assert {item["id"] for item in data["items"]} == {"temp", "models_cache", "training_cache"}
    cleaned = client.post("/api/storage/clean", headers=auth, json={"ids": ["temp"]})
    assert cleaned.status_code == 200
    assert "freed_bytes" in cleaned.json()
