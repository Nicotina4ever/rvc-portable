"""Aggiornamenti sicuri: verifica hash, protezione dati utente, rollback."""

from __future__ import annotations

import json
import zipfile

import pytest

from app.updates import UpdateError, apply_update, build_manifest, rollback_update, sha256_file


def _make_package(tmp_path, files, arc_prefix=""):
    source = tmp_path / "source"
    for rel, text in files.items():
        target = source / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    manifest = build_manifest(str(source), "9.9.9", ["web/old.js"])
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    archive = tmp_path / "update.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for rel in files:
            zf.write(source / rel, arc_prefix + rel)
        zf.writestr(arc_prefix + "web/old.js", "vecchio")
    return str(archive), str(manifest_path)


def test_update_applies_and_rolls_back_preserving_user_data(tmp_path):
    root = tmp_path / "install"
    (root / "app").mkdir(parents=True)
    (root / "app" / "core.py").write_text("vecchio", encoding="utf-8")
    (root / "web").mkdir()
    (root / "web" / "old.js").write_text("vecchio", encoding="utf-8")
    (root / "data").mkdir()
    (root / "data" / "settings.json").write_text("{\"utente\":true}", encoding="utf-8")
    (root / "models").mkdir()
    (root / "models" / "voce.bin").write_text("binario", encoding="utf-8")
    (root / "Modelli").mkdir()
    (root / "Modelli" / "voce.pth").write_text("pesi", encoding="utf-8")
    archive, manifest = _make_package(tmp_path, {
        "app/core.py": "nuovo", "web/new.js": "nuovo js", "docs/aggiorna.md": "note",
    })
    digest = sha256_file(archive)
    result = apply_update(archive, manifest, str(root), digest)
    assert result["applied"] == 3 and result["removed"] == 1
    assert (root / "app" / "core.py").read_text(encoding="utf-8") == "nuovo"
    assert (root / "web" / "new.js").is_file()
    assert not (root / "web" / "old.js").exists()
    assert (root / "data" / "settings.json").read_text(encoding="utf-8") == "{\"utente\":true}"
    assert (root / "models" / "voce.bin").is_file()
    assert (root / "Modelli" / "voce.pth").is_file()

    back = rollback_update(str(root))
    assert back["restored"] >= 2
    assert (root / "app" / "core.py").read_text(encoding="utf-8") == "vecchio"
    assert (root / "web" / "old.js").read_text(encoding="utf-8") == "vecchio"
    assert not (root / "web" / "new.js").exists()
    assert not (root / "docs" / "aggiorna.md").exists()
    assert (root / "data" / "settings.json").is_file()


def test_update_rejects_bad_hash_and_user_paths(tmp_path):
    root = tmp_path / "install"
    root.mkdir()
    (root / "app").mkdir()
    (root / "app" / "core.py").write_text("vecchio", encoding="utf-8")
    archive, manifest = _make_package(tmp_path, {"app/core.py": "nuovo"})
    with pytest.raises(UpdateError) as bad:
        apply_update(archive, manifest, str(root), "0" * 64)
    assert bad.value.code == "update_hash_mismatch"
    payload = json.loads(open(manifest, encoding="utf-8").read())
    payload["files"] = [{"path": "data/settings.json", "sha256": "0" * 64}]
    open(manifest, "w", encoding="utf-8").write(json.dumps(payload))
    with pytest.raises(UpdateError) as forbidden:
        apply_update(archive, manifest, str(root))
    assert forbidden.value.code == "update_path_forbidden"
    assert (root / "app" / "core.py").read_text(encoding="utf-8") == "vecchio"
