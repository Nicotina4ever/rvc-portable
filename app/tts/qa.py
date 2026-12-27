"""QA ASR con LFM3-Audio-2B in llama.cpp, tutto dentro la cartella progetto."""

from __future__ import annotations

import json
import os
import subprocess
import time
from typing import Any, Dict, Optional

from .profiles import qa_use_gpu
from .service_errors import TtsError

MODEL_FILE = "LFM3-Audio-2B-Q8_0.gguf"
MMPROJ_FILE = "mmproj-LFM3-Audio-2B-Q8_0.gguf"


def qa_available(paths) -> bool:
    binary = os.path.join(paths.app_root, "runtime", "llama", "llama-cli.exe" if os.name == "nt" else "llama-cli")
    models = os.path.join(paths.models_cache_dir, "lfm3-audio-2b")
    return (
        os.path.isfile(binary)
        and os.path.isfile(os.path.join(models, MODEL_FILE))
        and os.path.isfile(os.path.join(models, MMPROJ_FILE))
    )


def _parse_transcript(text: str) -> str:
    text = text.replace("\r", "")
    lines = text.splitlines()
    collecting = False
    collected = []
    for line in lines:
        stripped = line.strip()
        if stripped == "> <__media__>" or stripped == "<__media__>":
            collecting = True
            continue
        if collecting:
            if stripped.startswith("[ Prompt:") or stripped.startswith("> "):
                break
            if stripped:
                collected.append(stripped)
    if collected:
        return " ".join(collected).strip()
    # fallback: ultima riga utile prima del riepilogo
    candidates = [
        line.strip() for line in lines
        if line.strip() and not line.startswith("build") and not line.startswith("model")
        and "Prompt:" not in line and not line.strip().startswith(("llama_", "ggml", "system", "main:", "common:"))
    ]
    return candidates[-1] if candidates else ""


def _run_llama(paths, wav_path: str, system_prompt: str, timeout: int = 600) -> Dict[str, Any]:
    if not os.path.isfile(wav_path):
        raise TtsError("File audio per QA non trovato", "tts_audio_missing")
    binary = os.path.join(paths.app_root, "runtime", "llama", "llama-cli.exe" if os.name == "nt" else "llama-cli")
    models = os.path.join(paths.models_cache_dir, "lfm3-audio-2b")
    model = os.path.join(models, MODEL_FILE)
    mmproj = os.path.join(models, MMPROJ_FILE)
    if not (os.path.isfile(binary) and os.path.isfile(model) and os.path.isfile(mmproj)):
        raise TtsError("QA LFM non installato: runtime/llama o modelli LFM3-Audio-2B mancanti", "tts_qa_missing")
    env = os.environ.copy()
    tmp = os.path.join(paths.tmp_dir, "llama")
    os.makedirs(tmp, exist_ok=True)
    env["TMP"] = tmp
    env["TEMP"] = tmp
    command = [
        binary,
        "-m", model,
        "--mmproj", mmproj,
        "--audio", wav_path,
        "-sys", system_prompt,
        "-p", "<__media__>",
        "--temp", "0",
        "--reasoning", "off",
        "-ngl", "99" if qa_use_gpu() else "0",
        "-c", "8192",
        "-n", "256",
        "--no-display-prompt",
    ]
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    started = time.time()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            creationflags=creationflags,
        )
    except subprocess.TimeoutExpired as exc:
        raise TtsError("QA LFM: tempo scaduto", "tts_qa_timeout") from exc
    output = (completed.stdout or "") + "\n" + (completed.stderr or "")
    transcript = _parse_transcript(output)
    if not transcript:
        raise TtsError("QA LFM: trascrizione vuota", "tts_qa_failed")
    return {
        "transcript": transcript,
        "seconds": round(time.time() - started, 2),
        "model": MODEL_FILE,
    }


def transcribe(paths, wav_path: str, language: str = "Italian", timeout: int = 600) -> Dict[str, Any]:
    result = _run_llama(paths, wav_path, "Perform ASR in %s." % language, timeout=timeout)
    result["language"] = language
    return result


def analyze_voice(paths, wav_path: str, timeout: int = 600) -> Dict[str, Any]:
    system = "Rispondi in italiano con una frase: sesso della voce (maschile o femminile), eta approssimativa, tono."
    result = _run_llama(paths, wav_path, system, timeout=timeout)
    text = str(result.get("transcript") or "").lower()
    gender = "female" if ("femminil" in text or "donna" in text) else ("male" if ("maschil" in text or "uomo" in text) else "")
    if gender == "female":
        speaker = "Vivian" if ("brillante" in text or "giovane" in text) else "Serena"
    elif gender == "male":
        speaker = "Aiden" if ("giovane" in text or "brillante" in text) else "Ryan"
    else:
        speaker = ""
    return {
        "description": result.get("transcript") or "",
        "gender": gender,
        "speaker": speaker,
        "seconds": result.get("seconds"),
        "model": result.get("model"),
    }

def _run_llama_text(paths, system_prompt: str, prompt: str, timeout: int = 120) -> str:
    binary = os.path.join(paths.app_root, "runtime", "llama", "llama-cli.exe" if os.name == "nt" else "llama-cli")
    models = os.path.join(paths.models_cache_dir, "lfm3-audio-2b")
    model = os.path.join(models, MODEL_FILE)
    if not (os.path.isfile(binary) and os.path.isfile(model)):
        raise TtsError("LFM non installato", "tts_qa_missing")
    command = [
        binary, "-m", model, "-sys", system_prompt, "-p", prompt,
        "--temp", "0", "--reasoning", "off", "-ngl", "99", "-c", "4096", "-n", "220", "--no-display-prompt",
    ]
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    completed = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, creationflags=creationflags,
    )
    return (completed.stdout or "") + "\n" + (completed.stderr or "")


def plan_variations(paths, chunks, feedback: str, scope: str = "auto", timeout: int = 120) -> Optional[Dict[str, Any]]:
    """Chiede a LFM un piano JSON: chunk da rifare, istruzione e motivo."""
    lines = []
    for number, chunk in enumerate(chunks or [], start=1):
        text = str(chunk.get("text") or "").replace("\n", " ")[:220]
        qa = chunk.get("qa") or {}
        qa_note = " QA segnalato WER %.2f" % float(qa.get("wer") or 0) if qa.get("flagged") else ""
        lock = " BLOCCATO" if chunk.get("locked") else ""
        lines.append("%d. [%s]%s%s" % (number, text, qa_note, lock))
    engines = []
    try:
        from .engines import capabilities_list
        engines = [
            {"id": item["variant_id"], "label": item["label"], "license": item.get("license", ""),
             "status": item.get("license_status", ""), "profile": item.get("profile", ""),
             "description": item.get("description", "")}
            for item in capabilities_list()
            if "0.6b" not in str(item.get("variant_id", "")).lower()
        ]
    except Exception:
        engines = []
    engine_text = "\n".join("- %s: %s [%s; %s]" % (e["id"], e["label"], e["description"], e["license"]) for e in engines)
    prompt = (
        "Chunk disponibili:\n" + "\n".join(lines) +
        "\n\nFeedback utente: \"\"\"" + str(feedback or "") + "\"\"\"\n"
        "Motori TTS disponibili (scegli solo tra questi):\n" + engine_text +
        "\n\nScegli i chunk citati nel feedback o segnalati dal QA, il motore adatto e una istruzione di regia concreta in inglese. "
        "Rispondi SOLO con JSON valido, senza testo fuori: "
        "{\"chunks\":[numeri dei chunk],\"engine\":\"id motore\",\"instruction\":\"English direction\",\"reason\":\"motivo breve in italiano\"}. "
        "Non includere chunk bloccati."
    )
    output = _run_llama_text(paths, "Sei un assistente di regia vocale. Rispondi solo con JSON valido, senza spiegazioni.", prompt, timeout=timeout)
    parsed = None
    decoder = json.JSONDecoder()
    for index, char in enumerate(output):
        if char != "{":
            continue
        try:
            candidate, _end = decoder.raw_decode(output[index:])
        except ValueError:
            continue
        if isinstance(candidate, dict) and "chunks" in candidate:
            parsed = candidate
    if not parsed:
        return None
    raw = parsed.get("chunks") or []
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",") if part.strip()]
    indices = []
    for item in raw if isinstance(raw, list) else []:
        try:
            indices.append(int(item))
        except (TypeError, ValueError):
            continue
    instruction = str(parsed.get("instruction") or "").strip()[:400]
    reason = str(parsed.get("reason") or "").strip()[:200]
    engine = str(parsed.get("engine") or "").strip()[:80]
    if not indices:
        return None
    return {"indices": indices, "instruction": instruction, "reason": reason, "engine": engine}

def plan_samples(paths, chunks, timeout: int = 120) -> Optional[Dict[str, Any]]:
    """LFM assegna a ogni chunk uno slot del kit voce."""
    lines = []
    for number, chunk in enumerate(chunks or [], start=1):
        text = str(chunk.get("text") or "").replace("\n", " ")[:240]
        lines.append("%d. %s" % (number, text))
    prompt = (
        "Chunk del copione:\n" + "\n".join(lines) +
        "\n\nAssegna a ogni chunk uno tra: neutral (narrazione normale), energetic (enfasi, grida, entusiasmo), light (tono colloquiale, ironico, leggero). "
        "Rispondi SOLO con JSON valido: {\"assignments\":{\"1\":\"neutral\",\"2\":\"energetic\"},\"reason\":\"motivo breve in italiano\"}."
    )
    output = _run_llama_text(paths, "Sei un assistente di regia vocale. Rispondi solo con JSON valido, senza spiegazioni.", prompt, timeout=timeout)
    parsed = None
    decoder = json.JSONDecoder()
    for index, char in enumerate(output):
        if char != "{":
            continue
        try:
            candidate, _end = decoder.raw_decode(output[index:])
        except ValueError:
            continue
        if isinstance(candidate, dict) and "assignments" in candidate:
            parsed = candidate
    if not parsed:
        return None
    raw = parsed.get("assignments") or {}
    result = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            try:
                number = int(key)
            except (TypeError, ValueError):
                continue
            slot = str(value).strip().lower()
            if slot in ("neutral", "energetic", "light"):
                result[number] = slot
    if not result:
        return None
    return {"assignments": result, "reason": str(parsed.get("reason") or "").strip()[:200]}

WORKFLOWS = ("cloni_voce", "narrazione", "personaggi", "voce_design", "emozioni", "doppiaggio")


def plan_workflow(paths, goal: str, profile: str, engines, timeout: int = 120) -> Optional[Dict[str, Any]]:
    engine_lines = "\n".join(
        "- %s: %s | %s | profilo %s" % (e["variant_id"], e["label"], e.get("description", ""), e.get("profile", ""))
        for e in engines
    )
    prompt = (
        "Richiesta dell'utente: \"" + str(goal or "").strip()[:800] + "\"\n"
        "Profilo hardware: " + str(profile) + " (A = 8 GB VRAM/32 GB RAM, B = solo CPU).\n"
        "Motori TTS:\n" + engine_lines + "\n\n"
        "Scegli il workflow tra: cloni_voce (clonare la voce da un audio), narrazione (testo lungo, continuità), "
        "personaggi (dialoghi/voci diverse), voce_design (creare una voce descrivendola), emozioni (tag/emozioni), doppiaggio (adattare un testo). "
        "Rispondi SOLO con JSON valido: {\"workflow\":\"uno dei valori\",\"engine\":\"variant_id\",\"reason\":\"motivo breve in italiano\",\"steps\":[\"3 passi brevi in italiano\"]}. "
        "Preferisci motori installati; se il profilo è B non scegliere chatterbox."
    )
    output = _run_llama_text(paths, "Sei un assistente di regia vocale. Rispondi solo con JSON valido.", prompt, timeout=timeout)
    parsed = None
    decoder = json.JSONDecoder()
    for index, char in enumerate(output):
        if char != "{":
            continue
        try:
            candidate, _end = decoder.raw_decode(output[index:])
        except ValueError:
            continue
        if isinstance(candidate, dict) and candidate.get("workflow") in WORKFLOWS and candidate.get("engine"):
            parsed = candidate
    if not parsed:
        return None
    workflows = parsed.get("workflow")
    engine = str(parsed.get("engine") or "").strip()
    steps = parsed.get("steps") or []
    if not isinstance(steps, list):
        steps = []
    return {
        "workflow": workflows, "engine": engine,
        "reason": str(parsed.get("reason") or "").strip()[:240],
        "steps": [str(item).strip()[:160] for item in steps if str(item).strip()][:4],
    }
