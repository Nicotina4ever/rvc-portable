"""Test dei controlli copy/palette."""

from __future__ import annotations

from tools import check_copy, check_ui


def test_check_copy_catches_banned_phrase_and_invisible():
    problems = check_copy.check_text("test", "Soluzione rivoluzionaria\u200b per te")
    assert any("vietata" in item for item in problems)
    assert any("invisibili" in item for item in problems)
    assert check_copy.check_text("test", "Premi Scarica e attendi.") == []


def test_locales_pass_copy_check():
    assert check_copy.check_locales() == []


def test_palette_hex_and_contrast():
    assert check_ui.check_hex_colors() == []
    assert check_ui.check_contrast() == []
