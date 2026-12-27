"""Divisione dello script italiano in chunk e normalizzazione QA."""

from __future__ import annotations

import re
import unicodedata
from typing import List

ABBREVIATIONS = (
    "sig.",
    "sig.ra",
    "dott.",
    "dott.ssa",
    "prof.",
    "avv.",
    "ing.",
    "ecc.",
    "es.",
    "n.",
    "art.",
    "pag.",
    "tel.",
    "cfr.",
    "vs.",
)

_SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")
_SPACE_RE = re.compile(r"\s+")


def _is_abbreviation(fragment: str) -> bool:
    stripped = fragment.strip().lower()
    for abbr in ABBREVIATIONS:
        if stripped.endswith(abbr):
            return True
    # iniziali singole: "G. Verdi"
    if re.search(r"(?:^|\s)[a-z]\.$", stripped):
        return True
    return False


def split_script(script: str, max_chars: int = 180) -> List[str]:
    text = _SPACE_RE.sub(" ", str(script or "").strip())
    if not text:
        return []
    max_chars = max(60, int(max_chars or 180))
    sentences: List[str] = []
    start = 0
    for match in _SENTENCE_RE.finditer(text):
        candidate = text[start:match.start()].strip()
        if candidate and _is_abbreviation(candidate):
            continue
        if candidate:
            sentences.append(candidate)
        start = match.end()
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)

    chunks: List[str] = []
    for sentence in sentences:
        if len(sentence) <= max_chars:
            chunks.append(sentence)
            continue
        # Frasi lunghe: prima alle virgole/punti e virgola, poi alle parole.
        parts = re.split(r"(?<=[,;:])\s+", sentence)
        current = ""
        for part in parts:
            if not part.strip():
                continue
            if not current:
                current = part.strip()
            elif len(current) + 1 + len(part.strip()) <= max_chars:
                current += " " + part.strip()
            else:
                chunks.extend(_split_words(current, max_chars))
                current = part.strip()
        if current:
            chunks.extend(_split_words(current, max_chars))
    return [chunk for chunk in chunks if chunk]


def _split_words(text: str, max_chars: int) -> List[str]:
    if len(text) <= max_chars:
        return [text]
    result: List[str] = []
    current = ""
    for word in text.split():
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current += " " + word
        else:
            result.append(current)
            current = word
    if current:
        result.append(current)
    return result


_TOKEN_RE = re.compile(r"[a-zàèéìòù0-9]+")


def qa_tokens(text: str) -> List[str]:
    normalized = unicodedata.normalize("NFKD", str(text or "")).lower()
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.replace("’", "'").replace("'", " ")
    normalized = re.sub(r"[^a-z0-9\s]", " ", normalized)
    return _TOKEN_RE.findall(normalized)


def word_error_rate(reference: str, hypothesis: str) -> dict:
    ref = qa_tokens(reference)
    hyp = qa_tokens(hypothesis)
    rows = len(ref) + 1
    cols = len(hyp) + 1
    dp = [[0] * cols for _ in range(rows)]
    for i in range(rows):
        dp[i][0] = i
    for j in range(cols):
        dp[0][j] = j
    for i in range(1, rows):
        for j in range(1, cols):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    # diff semplice word-level
    ops = []
    i, j = len(ref), len(hyp)
    while i > 0 or j > 0:
        if i > 0 and j > 0 and ref[i - 1] == hyp[j - 1]:
            ops.append({"op": "equal", "text": ref[i - 1]})
            i -= 1
            j -= 1
        elif i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + 1:
            ops.append({"op": "replace", "ref": ref[i - 1], "hyp": hyp[j - 1]})
            i -= 1
            j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            ops.append({"op": "delete", "ref": ref[i - 1]})
            i -= 1
        else:
            ops.append({"op": "insert", "hyp": hyp[j - 1]})
            j -= 1
    ops.reverse()
    errors = dp[len(ref)][len(hyp)]
    return {
        "wer": round(errors / max(1, len(ref)), 4),
        "errors": errors,
        "reference_words": len(ref),
        "hypothesis_words": len(hyp),
        "ops": ops,
    }
