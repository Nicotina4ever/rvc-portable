"""Asset RVC 3.12: download autonomo di HuBERT e RMVPE con verifica."""

from __future__ import annotations

import hashlib
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Optional

REPO = "lj1995/VoiceConversionWebUI"
REVISION = "e6d0c1a17da07c33557852f9dfa2bd44cc75737d"
BASE = "https://huggingface.co/%s/resolve/%s/" % (REPO, REVISION)
FILES = (
    ("hubert_base/config.json", "hubert_base/config.json", 1492, ""),
    ("hubert_base/preprocessor_config.json", "hubert_base/preprocessor_config.json", 225, ""),
    ("hubert_base/pytorch_model.bin", "hubert_base/pytorch_model.bin", 189206711, "cc8c20f4b90a520757260197a3ff2505705a7adbd20ad9eeaa4e1a9b38442ef5"),
    ("rmvpe/rmvpe.pt", "rmvpe.pt", 181184272, "6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193"),
)


def assets_root() -> Path:
    value = os.environ.get("RVC312_ASSETS_DIR")
    if value:
        return Path(value).expanduser().resolve()
    return (Path(__file__).resolve().parent / "assets").resolve()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _valid(path: Path, size: int, sha: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    return not sha or _sha256(path) == sha


def ensure_rvc_assets(root: Optional[Path] = None, progress: Optional[Callable[[str, int, int], None]] = None) -> Path:
    target = Path(root) if root else assets_root()
    target.mkdir(parents=True, exist_ok=True)
    for rel, source, size, sha in FILES:
        dest = target / rel
        if _valid(dest, size, sha):
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        temp = dest.with_suffix(dest.suffix + ".part")
        url = BASE + "/".join(urllib.parse.quote(part) for part in source.split("/")) + "?download=true"
        request = urllib.request.Request(url, headers={"User-Agent": "rvc-portable"})
        with urllib.request.urlopen(request, timeout=120) as response, open(temp, "wb") as handle:
            done = 0
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                handle.write(block)
                done += len(block)
                if progress:
                    progress(rel, done, size)
        if temp.stat().st_size != size or (sha and _sha256(temp) != sha):
            temp.unlink(missing_ok=True)
            raise RuntimeError("Asset non valido dopo il download: " + rel)
        os.replace(temp, dest)
    return target


if __name__ == "__main__":
    def report(name, done, total):
        if done == total or total <= 0:
            print("%s: %d/%d" % (name, done, total), flush=True)
    print(ensure_rvc_assets(progress=report))
