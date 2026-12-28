"""Preparatore di istruzioni per Qwen3-TTS, in italiano.

Produce un testo ``instruct`` per CustomVoice/VoiceDesign e avvisi per Base.
Non invia mai tag inline ai modelli ufficiali.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from .engines import find_caps

TAG_RE = re.compile(r"\[([^\[\]]{1,32})\]")


def detect_tags(text: str) -> List[str]:
    return TAG_RE.findall(str(text or ""))


def _find(words: List[str], text: str) -> str:
    lowered = text.lower()
    for word in words:
        if word in lowered:
            return word
    return ""


def prepare_prompt(
    intent: str,
    variant_id: str = "qwen3-tts-1.7b-customvoice",
    language: str = "Italian",
    text: str = "",
    strip_tags: bool = False,
    engine_id: str = "qwen3-tts",
) -> Dict[str, Any]:
    # engine_id resta per compatibilità: la variante risolve il motore da sola.
    caps = find_caps(variant_id)
    raw_intent = str(intent or "").strip()
    raw_text = str(text or "")
    tags = detect_tags(raw_text) + detect_tags(raw_intent)
    warnings: List[str] = []

    if tags and not caps.supports_inline_tags:
        warnings.append(
            "Tag inline non supportati da questa variante: %s. Descrivi l'effetto nell'istruzione."
            % ", ".join(sorted(set(tags)))
        )

    if raw_intent.lower().find("[" + (tags[0] if tags else "\0") + "]") != -1:
        clean_intent = TAG_RE.sub("", raw_intent).strip()
    else:
        clean_intent = TAG_RE.sub("", raw_intent).strip()
    clean_text = TAG_RE.sub("", raw_text).strip() if strip_tags else raw_text

    tone = _find(
        ["ironic", "sarcastic", "arrabbiat", "felice", "triste", "calm", "teso", "informale", "serio", "entusiast", "neutro"],
        clean_intent,
    )
    pace = _find(["veloce", "lento", "cadenza lenta", "ritmo rapido", "ritmo lento"], clean_intent)
    energy = _find(["energico", "sussurrat", "soffiato", "deciso", "tenero", "spento"], clean_intent)
    ending = _find(["risata", "sospiro", "finale sospeso", "finale deciso", "pausa finale"], clean_intent)

    parts: List[str] = []
    if tone:
        parts.append("tono %s" % tone)
    if pace:
        parts.append("ritmo %s" % pace)
    if energy:
        parts.append("voce %s" % energy)
    if ending:
        parts.append(ending if ending.startswith("finale") else "finale con %s" % ending)
    if clean_intent:
        parts.append(clean_intent)

    instruct = "Parla in italiano" + (", " + ", ".join(parts) if parts else "") + "."

    if not caps.supports_instruct:
        if caps.supports_inline_tags:
            warnings.append(
                "%s non accetta istruzioni di stile: usa i tag inline nel testo (es. [laugh], [sigh])." % caps.label
            )
        else:
            warnings.append(
                "%s non accetta istruzioni di stile: usa CustomVoice o VoiceDesign per il tono." % caps.label
            )
        instruct = ""
    elif caps.requires_instruction and not instruct:
        warnings.append("VoiceDesign richiede una descrizione della voce o dello stile.")

    return {
        "variant_id": caps.variant_id,
        "language": language,
        "instruct": instruct,
        "warnings": warnings,
        "tags_detected": sorted(set(tags)),
        "text_clean": clean_text,
        "capabilities": caps.to_dict(),
    }
