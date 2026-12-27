"""Client worker TTS con un finto worker JSONL."""

from __future__ import annotations

import sys

from app.tts.worker_client import TtsWorkerClient


def test_worker_client_roundtrip_and_project_cache(paths, tmp_path):
    fake = tmp_path / "fake_worker.py"
    fake.write_text(
        "import json, sys, os\n"
        "print(json.dumps({'event': 'ready'}), flush=True)\n"
        "for line in sys.stdin:\n"
        "    req = json.loads(line)\n"
        "    if req.get('command') == 'shutdown':\n"
        "        print(json.dumps({'id': req.get('id'), 'ok': True, 'result': {}}), flush=True); break\n"
        "    if req.get('command') == 'load':\n"
        "        res = {'loaded': True, 'hf': os.environ.get('HF_HOME'), 'tmp': os.environ.get('TMP')}\n"
        "    else:\n"
        "        res = {'ok': True, 'text': req.get('text')}\n"
        "    print(json.dumps({'id': req.get('id'), 'ok': True, 'result': res}), flush=True)\n",
        encoding="utf-8",
    )
    client = TtsWorkerClient(
        sys.executable,
        str(fake),
        models_dir=paths.models_cache_dir,
        tmp_dir=paths.tmp_dir,
        logs_dir=paths.logs_dir,
        device="0",
    )
    try:
        loaded = client.load("C:/models/base", "qwen3-tts-1.7b-base")
        assert loaded["loaded"] is True
        assert loaded["hf"].startswith(paths.models_cache_dir)
        assert loaded["tmp"].startswith(paths.tmp_dir)
        result = client.synthesize({"text": "ciao"})
        assert result["text"] == "ciao"
    finally:
        client.close()
