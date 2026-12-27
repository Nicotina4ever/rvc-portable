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
