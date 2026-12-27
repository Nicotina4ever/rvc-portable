"""Controllo copy anti-slop su cataloghi e documenti.

Regole adattate per RVC Portable (vedi docs/COPY-STYLE.md). Le fonti sono MIT;
i testi sono stati riscritti, non copiati.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
from typing import Iterable, List

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALES = os.path.join(ROOT, "locales")

INVISIBLE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF]"
)
BANNED = [
    "rivoluzion",
    "potentissim",
    "all'avanguardia",
    "all’avanguardia",
    "senza sforzo",
    "intuitivo e potente",
    "definitivo",
    "magico",
    "next-gen",
    "game-chang",
    "seamless",
    "unleash",
    "delve",
    "elevate your",
    "in today's fast-paced",
    "look no further",
    "the future of",
    "take it to the next level",
    "non è solo",
    "non e' solo",
    "non solo",
    "al giorno d'oggi",
    "al giorno d’oggi",
    "nel mondo di oggi",
    "lasciati conquistare",
    "esperienza unica",
    "all-in-one",
    "state-of-the-art",
    "sblocca il potenziale",
    "porta il tuo audio",
]


def _iter_strings(value, path=""):
    if isinstance(value, dict):
        for key in sorted(value):
            yield from _iter_strings(value[key], "%s.%s" % (path, key) if path else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_strings(item, "%s[%d]" % (path, index))
    elif isinstance(value, str):
        yield path, value


def check_text(path: str, text: str) -> List[str]:
    problems: List[str] = []
    if INVISIBLE_RE.search(text):
        problems.append("%s: caratteri invisibili/bidi" % path)
    if EMOJI_RE.search(text):
        problems.append("%s: emoji nel testo" % path)
    lowered = text.lower()
    for word in BANNED:
        if word in lowered:
            problems.append("%s: frase vietata «%s»" % (path, word))
    return problems


def check_locales(locales_dir: str = LOCALES) -> List[str]:
    problems: List[str] = []
    for name in sorted(os.listdir(locales_dir)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(locales_dir, name)
        try:
            data = json.load(io.open(path, encoding="utf-8"))
        except Exception as exc:
            problems.append("%s: JSON non leggibile: %s" % (name, exc))
            continue
        for key, value in _iter_strings(data):
            problems.extend(check_text("%s:%s" % (name, key), value))
    return problems


def _strip_fences(text: str) -> str:
    lines = []
    fenced = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            lines.append(line)
    return "\n".join(lines)


def check_docs(paths: Iterable[str]) -> List[str]:
    problems: List[str] = []
    for path in paths:
        if os.path.basename(path) in ("COPY-STYLE.md", "UI-STYLE.md"):
            continue
        try:
            text = io.open(path, encoding="utf-8").read()
        except OSError:
            continue
        for number, line in enumerate(_strip_fences(text).splitlines(), start=1):
            lowered = line.lower()
            for word in BANNED:
                if word in lowered:
                    problems.append("%s:%d: frase vietata «%s»" % (os.path.basename(path), number, word))
            if INVISIBLE_RE.search(line):
                problems.append("%s:%d: caratteri invisibili" % (os.path.basename(path), number))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Controllo copy RVC Portable")
    parser.add_argument("--locales", default=LOCALES)
    parser.add_argument("--docs", nargs="*", default=[])
    args = parser.parse_args(argv)
    problems = check_locales(args.locales)
    if args.docs:
        problems.extend(check_docs(args.docs))
    if problems:
        for item in problems:
            print("ERRORE copy: %s" % item)
        return 1
    print("Copy OK (nessuna frase vietata o emoji nei testi).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
