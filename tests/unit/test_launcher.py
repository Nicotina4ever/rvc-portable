"""Test della riapertura dell'istanza esistente in modalità app."""

from __future__ import annotations

from types import SimpleNamespace

from app import launcher


def test_open_existing_uses_app_window(monkeypatch, capsys):
    calls = []

    def fake_open(url, args, paths):
        calls.append((url, args, paths))
        return None, "app-mode"

    monkeypatch.setattr(launcher, "_open_browser", fake_open)
    args = SimpleNamespace(headless=False, browser="auto")
    launcher._open_existing("http://127.0.0.1:1234/?t=x", args, "paths")
    assert calls and calls[0][0] == "http://127.0.0.1:1234/?t=x"
    assert calls[0][2] == "paths"


def test_open_existing_headless_prints_url(capsys):
    args = SimpleNamespace(headless=True, browser="auto")
    launcher._open_existing("http://127.0.0.1:1234/?t=x", args, "paths")
    assert "http://127.0.0.1:1234/?t=x" in capsys.readouterr().out
