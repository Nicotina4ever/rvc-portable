"""Servizio TTS: sintesi chunk con worker finto, take e progetto."""

from __future__ import annotations

import os
import sys

from app.tts.service import TtsService


def test_synthesize_chunk_with_fake_worker(paths, manager, monkeypatch, tmp_path):
    fake = tmp_path / "fake_qwen.py"
    fake.write_text(
        "import json, sys, wave\n"
        "print(json.dumps({'event': 'ready'}), flush=True)\n"
        "for line in sys.stdin:\n"
        "    req = json.loads(line)\n"
        "    cmd = req.get('command')\n"
        "    if cmd == 'load': res = {'loaded': True}\n"
        "    elif cmd == 'synthesize':\n"
        "        out = req['output']; import os; os.makedirs(os.path.dirname(out), exist_ok=True)\n"
        "        with wave.open(out, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b'\\0\\0' * 2400)\n"
        "        res = {'output': out, 'sample_rate': 24000, 'seconds': 0.01, 'duration_s': 0.1}\n"
        "    elif cmd == 'shutdown':\n"
        "        print(json.dumps({'id': req.get('id'), 'ok': True, 'result': {}}), flush=True); break\n"
        "    else: res = {}\n"
        "    print(json.dumps({'id': req.get('id'), 'ok': True, 'result': res}), flush=True)\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("RVC_TTS_PYTHON", sys.executable)
    monkeypatch.setenv("RVC_TTS_WORKER", str(fake))
    service = TtsService(paths, manager)
    monkeypatch.setattr(service, "_model_path", lambda variant: (str(tmp_path / "model"), "qwen3-tts-customvoice-1.7b", "test"))
    project = service.store.create("Spot", "Una frase di prova.", variant_id="qwen3-tts-1.7b-customvoice")
    project["tts"]["speaker"] = "Vivian"
    project = service.store.split(project["id"])
    result = service.synthesize(project["id"], "c0001")
    take = result["take"]
    assert take["id"] == "t0001" and take["raw_path"].endswith("c0001_t0001_raw.wav")
    assert os.path.isfile(os.path.join(service.store._dir(project["id"]), take["raw_path"]))
    assert result["project"]["chunks"][0]["active_take"] == "t0001"
    assert result["project"]["chunks"][0]["status"] == "generated"
