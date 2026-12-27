"""Ricerca (e download) dei pesi necessari al training.

- HuBERT e RMVPE arrivano dal runtime ``rvc_python`` gia' installato.
- I generatori/discriminatori pre-addestrati (``f0G48k.pth``, ``f0D48k.pth``,
  ...) vengono cercati in ordine: cartella configurata, cartella dell'app,
  installazioni RVC locali note; se mancano e il download e' abilitato si
  scaricano da HuggingFace (repo ufficiale VoiceConversionWebUI).
"""

from __future__ import annotations

import os
from importlib import util as importlib_util
from typing import Any, Callable, Dict, List, Optional

USER_AGENT = "RVC-Portable/training"

COMPONENT_BY_FAMILY = {
    ("pretrained_v2", 48000): "training-pretrained-v2-48k",
    ("pretrained_v2", 32000): "training-pretrained-v2-32k",
    ("pretrained", 48000): "training-pretrained-v1-48k",
    ("pretrained", 40000): "training-pretrained-v1-40k",
    ("pretrained", 32000): "training-pretrained-v1-32k",
}


def component_for(sample_rate: int, version: str) -> str:
    family = pretrained_family(version, sample_rate)
    if family == "pretrained_v2" and int(sample_rate) == 40000:
        family = "pretrained"
    return COMPONENT_BY_FAMILY.get((family, int(sample_rate)), "")

Progress = Callable[[str], None]


def runtime_base_model_dir(paths=None) -> Optional[str]:
    """Cartella ``base_model`` di rvc_python, senza importare torch."""
    if paths is not None:
        runtime = getattr(paths, "runtime_dir", "")
        if runtime:
            candidate = os.path.join(
                runtime, "Lib", "site-packages", "rvc_python", "base_model"
            )
            if os.path.isdir(candidate):
                return candidate
            candidate = os.path.join(
                runtime, "lib", "python3.9", "site-packages", "rvc_python", "base_model"
            )
            if os.path.isdir(candidate):
                return candidate
    try:
        spec = importlib_util.find_spec("rvc_python")
        origin = getattr(spec, "origin", "") if spec is not None else ""
        if origin:
            candidate = os.path.join(os.path.dirname(os.path.abspath(origin)), "base_model")
            if os.path.isdir(candidate):
                return candidate
    except (ImportError, ValueError):
        pass
    return None


def resolve_runtime_model(filename: str, paths=None) -> Optional[str]:
    base = runtime_base_model_dir(paths)
    if not base:
        return None
    candidate = os.path.join(base, filename)
    return candidate if os.path.isfile(candidate) else None


def pretrained_family(version: str, sample_rate: int) -> str:
    """40k e v1 usano la famiglia storica; v2 usa pretrained_v2."""
    if str(version).lower() == "v1" or int(sample_rate) == 40000:
        return "pretrained"
    return "pretrained_v2"


def pretrained_filenames(sample_rate: int, f0: bool) -> Dict[str, str]:
    sr = "%dk" % (int(sample_rate) // 1000)
    if f0:
        return {"g": "f0G%s.pth" % sr, "d": "f0D%s.pth" % sr}
    return {"g": "G%s.pth" % sr, "d": "D%s.pth" % sr}


def assets_dir(paths, settings) -> str:
    configured = str(getattr(settings.training, "assets_dir", "") or "").strip()
    return configured or os.path.join(paths.training_dir, "assets")


def pretrained_dirs(paths, settings, family: str) -> List[str]:
    ordered: List[str] = []
    configured = str(getattr(settings.training, "pretrained_dir", "") or "").strip()
    if configured:
        ordered.append(configured)
        ordered.append(os.path.join(configured, family))
    base = assets_dir(paths, settings)
    ordered.append(os.path.join(base, family))
    ordered.append(base)
    env_dir = os.environ.get("RVC_TRAINING_ASSETS_DIR", "").strip()
    if env_dir:
        ordered.append(env_dir)
        ordered.append(os.path.join(env_dir, family))
    seen: List[str] = []
    for directory in ordered:
        if directory and directory not in seen:
            seen.append(directory)
    return seen


def find_pretrained(paths, settings, sample_rate: int, f0: bool, version: str) -> Dict[str, Any]:
    family = pretrained_family(version, sample_rate)
    names = pretrained_filenames(sample_rate, f0)
    directories = pretrained_dirs(paths, settings, family)
    found: Dict[str, str] = {}
    for key, filename in names.items():
        for directory in directories:
            candidate = os.path.join(directory, filename)
            if os.path.isfile(candidate):
                found[key] = candidate
                break
    missing = [filename for key, filename in names.items() if key not in found]
    return {
        "family": family,
        "filenames": names,
        "found": found,
        "missing": missing,
        "dirs": directories,
        "complete": not missing,
    }


def ensure_pretrained(
    paths,
    settings,
    sample_rate: int,
    f0: bool,
    version: str,
    on_log: Optional[Progress] = None,
    component_service=None,
) -> Dict[str, Any]:
    """Restituisce i percorsi G/D, scaricandoli tramite il catalogo componenti."""
    info = find_pretrained(paths, settings, sample_rate, f0, version)
    if info["complete"]:
        return info
    if not bool(getattr(settings.training, "auto_download_assets", True)):
        return info

    component_id = component_for(sample_rate, version)
    if not component_id:
        info["download_error"] = "Nessun componente per %s %s" % (version, sample_rate)
        return info
    try:
        from ..components import ComponentService

        service = component_service or ComponentService(paths, settings)
        service.ensure_sync(component_id)
    except Exception as exc:
        if on_log:
            on_log("Impossibile scaricare i pesi %s: %s" % (component_id, exc))
        info["download_error"] = str(exc)
    refreshed = find_pretrained(paths, settings, sample_rate, f0, version)
    refreshed["component_id"] = component_id
    return refreshed


def assets_status(paths, settings, sample_rate: int, f0: bool, version: str) -> Dict[str, Any]:
    hubert = resolve_runtime_model("hubert_base.pt", paths)
    rmvpe = resolve_runtime_model("rmvpe.pt", paths)
    pretrained = find_pretrained(paths, settings, sample_rate, f0, version)
    issues: List[str] = []
    if not hubert:
        issues.append("hubert_base.pt assente nel runtime")
    if not rmvpe:
        issues.append("rmvpe.pt assente nel runtime")
    if not pretrained["complete"]:
        issues.append(
            "Pesi pre-addestrati mancanti: %s" % ", ".join(pretrained["missing"])
        )
    return {
        "hubert": hubert,
        "rmvpe": rmvpe,
        "pretrained": pretrained,
        "component_id": component_for(sample_rate, version),
        "issues": issues,
        "ready": not issues,
    }
