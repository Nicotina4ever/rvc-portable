"""Controllo UI: colori solo dai token, contrasto delle coppie principali."""

from __future__ import annotations

import argparse
import glob
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = os.path.join(ROOT, "web", "css")
TOKENS = os.path.join(CSS, "tokens.css")
HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")

# Coppie (fg, bg, soglia) verificate per tema scuro e chiaro.
PAIRS = [
    ("text", "bg", 7.0),
    ("text", "surface", 7.0),
    ("text-dim", "surface", 4.5),
    ("text-dim", "bg", 4.5),
    ("text-mute", "bg", 3.5),
    ("accent-contrast", "accent", 4.5),
    ("accent-contrast", "accent-hover", 4.5),
    ("accent-strong", "bg", 4.5),
]


def parse_hex(value: str) -> str:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return "#" + value


def parse_tokens() -> dict:
    text = io.open(TOKENS, encoding="utf-8").read()
    themes = {}
    root_end = text.find('[data-theme="light"]')
    root = text[:root_end] if root_end != -1 else text
    light = text[root_end:] if root_end != -1 else ""
    for name, chunk in (("dark", root), ("light", light)):
        tokens = {}
        for key, value in re.findall(r"--([a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\s*;", chunk):
            tokens[key] = parse_hex(value)
        themes[name] = tokens
    return themes


def luminance(hex_color: str) -> float:
    hex_color = parse_hex(hex_color)
    channels = [int(hex_color[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    high, low = max(la, lb), min(la, lb)
    return (high + 0.05) / (low + 0.05)


def check_hex_colors() -> list:
    problems = []
    for path in sorted(glob.glob(os.path.join(CSS, "*.css"))):
        if os.path.abspath(path) == os.path.abspath(TOKENS):
            continue
        text = io.open(path, encoding="utf-8").read()
        for number, line in enumerate(text.splitlines(), start=1):
            if HEX_RE.search(line):
                problems.append("%s:%d: colore esadecimale fuori da tokens.css" % (os.path.basename(path), number))
    return problems


def check_contrast() -> list:
    problems = []
    themes = parse_tokens()
    for theme, tokens in themes.items():
        for fg, bg, minimum in PAIRS:
            if fg not in tokens or bg not in tokens:
                problems.append("%s: token mancante %s/%s" % (theme, fg, bg))
                continue
            ratio = contrast(tokens[fg], tokens[bg])
            if ratio + 1e-6 < minimum:
                problems.append(
                    "%s: contrasto %s su %s = %.2f (minimo %.1f)" % (theme, fg, bg, ratio, minimum)
                )
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Controllo UI e palette")
    parser.add_argument("--no-contrast", action="store_true")
    args = parser.parse_args(argv)
    problems = check_hex_colors()
    if not args.no_contrast:
        problems.extend(check_contrast())
    if problems:
        for item in problems:
            print("ERRORE UI: %s" % item)
        return 1
    print("UI OK: colori solo dai token e contrasto verificato.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
