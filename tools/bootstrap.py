"""Setup e verifica dell'ambiente multi-OS (runtime unificato Python 3.12).

Windows: usa ``runtime/`` (Python 3.12) e installa/aggiorna i requirements.
macOS/Linux: crea ``runtime/`` come virtualenv Python 3.12 con i pin verificati.

Uso:
    python tools/bootstrap.py --check
    python tools/bootstrap.py --install
    python tools/bootstrap.py --install --profile cpu
    python tools/bootstrap.py --install --profile cpu --no-training
    python tools/bootstrap.py --restore "Progetto/archivio.zip"
    python tools/bootstrap.py --dev
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from typing import List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IS_WINDOWS = os.name == "nt"
RUNTIME_DIR = os.path.join(ROOT, "runtime")
DEV_TARGET = os.path.join(ROOT, ".dev", "site-packages")
DEV_PTH = (
    os.path.join(RUNTIME_DIR, "Lib", "site-packages", "zz_dev_site_packages.pth")
    if IS_WINDOWS
    else None
)

PROBE = r"""
import json, sys, os, importlib.util
out = {"python": sys.version.split()[0], "executable": sys.executable}
def spec(name):
    try:
        return importlib.util.find_spec(name)
    except Exception:
        return None
out["fastapi"] = spec("fastapi") is not None
out["requests"] = spec("requests") is not None
out["soundfile"] = spec("soundfile") is not None
out["av"] = spec("av") is not None
out["transformers"] = spec("transformers") is not None
out["qwen_tts"] = spec("qwen_tts") is not None
out["chatterbox"] = spec("chatterbox") is not None
out["rvc312"] = os.path.isfile(os.path.join(os.getcwd(), "app", "rvc312", "worker.py"))
out["training"] = spec("matplotlib") is not None
try:
    import torch
    out["torch"] = torch.__version__
    out["cuda"] = bool(torch.cuda.is_available())
    out["gpu"] = torch.cuda.get_device_name(0) if out["cuda"] else ""
except Exception as exc:
    out["torch"] = ""
    out["cuda"] = False
    out["torch_error"] = repr(exc)
out["engine_ok"] = bool(out.get("torch") and out.get("transformers") and out.get("rvc312"))
base = os.path.join(os.getcwd(), "models", "rvc312-base")
out["base_models"] = {}
for rel in ("hubert_base/config.json", "hubert_base/pytorch_model.bin", "rmvpe/rmvpe.pt"):
    path = os.path.join(base, rel.replace("/", os.sep))
    if os.path.isfile(path):
        out["base_models"][rel] = os.path.getsize(path)
print(json.dumps(out))
"""

BASE_MODELS_SCRIPT = r"""
import os, sys
sys.path.insert(0, os.getcwd())
os.environ.setdefault("RVC312_ASSETS_DIR", os.path.join(os.getcwd(), "models", "rvc312-base"))
from app.rvc312.rvc312_assets import ensure_rvc_assets
print("asset RVC 3.12 in %s" % ensure_rvc_assets(), flush=True)
"""


def _runtime_python() -> Optional[str]:
    candidates = (
        [os.path.join(RUNTIME_DIR, "python.exe")]
        if IS_WINDOWS
        else [os.path.join(RUNTIME_DIR, "bin", "python3")]
    )
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def _run(cmd: List[str], env=None, check: bool = True) -> int:
    print("$ " + " ".join(cmd), flush=True)
    completed = subprocess.run(cmd, cwd=ROOT, env=env)
    if check and completed.returncode != 0:
        raise SystemExit("comando fallito con codice %d" % completed.returncode)
    return completed.returncode


def detect_system() -> dict:
    return {
        "os": sys.platform,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "runtime_python": _runtime_python(),
    }


def verify(python: str) -> dict:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("RVC312_ASSETS_DIR", os.path.join(ROOT, "models", "rvc312-base"))
    completed = subprocess.run(
        [python, "-B", "-c", PROBE], capture_output=True, text=True, env=env, cwd=ROOT
    )
    if completed.returncode != 0:
        return {"error": (completed.stderr or "").strip()[-800:]}
    try:
        return json.loads(completed.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": "risposta non valida: %r" % completed.stdout[-300:]}


def check(json_output: bool = False) -> int:
    python = _runtime_python()
    report = detect_system()
    if not python:
        report["status"] = "runtime_mancante"
        report["hint"] = (
            "Ripristina il runtime: python tools/bootstrap.py --restore <archivio>"
            if IS_WINDOWS
            else "Esegui: python tools/bootstrap.py --install"
        )
        print(json.dumps(report, indent=2) if json_output else _human(report))
        return 2
    probe = verify(python)
    report["probe"] = probe
    engine_ok = bool(probe.get("engine_ok"))
    report["status"] = "ok" if engine_ok else "engine_incompleto"
    if json_output:
        print(json.dumps(report, indent=2))
    else:
        _human(report)
    return 0 if engine_ok else 1


def _human(report: dict) -> str:
    lines = ["RVC Portable — verifica ambiente", ""]
    for key in ("os", "platform", "machine", "python", "runtime_python", "status"):
        lines.append("%-16s %s" % (key + ":", report.get(key, "")))
    probe = report.get("probe") or {}
    if probe:
        lines.append("")
        lines.append("%-16s %s" % ("motore:", "OK" if probe.get("engine_ok") else "INCOMPLETO"))
        lines.append("%-16s %s" % ("python runtime:", probe.get("python", "?")))
        lines.append("%-16s %s" % ("torch:", probe.get("torch") or probe.get("torch_error", "?")))
        lines.append("%-16s %s" % ("cuda:", "si" if probe.get("cuda") else "no"))
        lines.append("%-16s %s" % ("training:", "si" if probe.get("training") else "no (--no-training)"))
        if probe.get("gpu"):
            lines.append("%-16s %s" % ("gpu:", probe["gpu"]))
        models = probe.get("base_models") or {}
        lines.append("%-16s %s" % ("pesi base:", ", ".join("%s %.0f MB" % (k, v / 1024 / 1024) for k, v in models.items()) or "SI SCARICANO AL PRIMO USO"))
    for key in ("hint", "error"):
        if report.get(key):
            lines.append("")
            lines.append("%s: %s" % (key.upper(), report[key]))
    text = "\n".join(lines)
    print(text)
    return text


def _python_version(path: str) -> str:
    try:
        completed = subprocess.run(
            [path, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
            capture_output=True, text=True, timeout=20,
        )
    except Exception:
        return ""
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _python_is_312(path: str) -> bool:
    return _python_version(path) == "3.12"


def _find_posix_python() -> Optional[str]:
    """Cerca un Python 3.12 (il runtime unificato usa torch 2.7 e transformers 4.57)."""
    for name in ("python3.12", "python3"):
        found = shutil.which(name)
        if found and _python_is_312(found):
            return found
    return None


def _nvidia_available() -> bool:
    """Rileva un driver NVIDIA disponibile (nvidia-smi), senza importare torch."""
    if not IS_WINDOWS:
        return False
    try:
        completed = subprocess.run(
            ["nvidia-smi", "-L"], capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return completed.returncode == 0
    except Exception:
        return False


def _nvidia_auto_profile() -> str:
    """Sceglie cu118/cu128 in base alla GPU NVIDIA; CPU se non c'e' NVIDIA."""
    if not IS_WINDOWS:
        return "cpu"
    try:
        listed = subprocess.run(
            ["nvidia-smi", "-L"], capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if listed.returncode != 0:
            return "cpu"
    except Exception:
        return "cpu"
    try:
        cap = subprocess.run(
            ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        first = (cap.stdout or "").strip().splitlines()[0].strip() if cap.stdout else ""
        if first and int(first.split(".")[0]) >= 9:
            return "cuda128"
    except Exception:
        pass
    return "cuda118"


def _torch_index(args) -> str:
    """Indice PyTorch per profilo: cu118 su Windows/Linux NVIDIA, PyPI su macOS."""
    if sys.platform == "darwin":
        return ""
    profile = str(getattr(args, "profile", "auto") or "auto")
    if profile == "cpu":
        return "https://download.pytorch.org/whl/cpu"
    if profile == "cuda118":
        return "https://download.pytorch.org/whl/cu118"
    if profile == "cuda128":
        return "https://download.pytorch.org/whl/cu128"
    if IS_WINDOWS:
        auto = _nvidia_auto_profile()
        return "https://download.pytorch.org/whl/" + {"cuda118": "cu118", "cuda128": "cu128"}.get(auto, "cpu")
    return ""


def _validate_profile(profile: str) -> None:
    if profile == "mps" and sys.platform != "darwin":
        raise SystemExit("Il profilo mps e' supportato solo su macOS (Metal); usa --profile cpu o cuda118.")
    if profile in ("cuda118", "cuda128") and sys.platform == "darwin":
        raise SystemExit("CUDA non e' disponibile su macOS: usa --profile mps oppure cpu.")


def _installed_torch_version(python: str) -> str:
    try:
        completed = subprocess.run(
            [python, "-c", "import importlib.metadata as m; print(m.version('torch'))"],
            capture_output=True, text=True, timeout=30,
        )
    except Exception:
        return ""
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _torch_variant(index: str) -> str:
    if index.endswith("/cpu"):
        return "+cpu"
    if index.endswith("/cu118"):
        return "+cu118"
    if index.endswith("/cu128"):
        return "+cu128"
    return ""


def ensure_base_models(python: str) -> int:
    """Scarica gli asset RVC 3.12 (HuBERT Transformers e RMVPE) in models/rvc312-base."""
    env = dict(os.environ)
    env.setdefault("RVC312_ASSETS_DIR", os.path.join(ROOT, "models", "rvc312-base"))
    return _run([python, "-B", "-c", BASE_MODELS_SCRIPT], env=env, check=False)


def _ensure_windows_root_pth(python: str) -> None:
    """Nel Python portabile Windows (._pth isolato) rende visibile la radice del progetto."""
    if not IS_WINDOWS:
        return
    site_packages = os.path.join(os.path.dirname(python), "Lib", "site-packages")
    if not os.path.isdir(site_packages):
        return
    path = os.path.join(site_packages, "_rvc_portable_root.pth")
    with open(path, "w", encoding="ascii") as handle:
        handle.write("../../..\n")


def install_runtime_packages(python: str, args) -> int:
    base = os.path.join(ROOT, "requirements", "base.txt")
    runtime = os.path.join(ROOT, "requirements", "runtime.txt")
    training = os.path.join(ROOT, "requirements", "training.txt")
    extras = os.path.join(ROOT, "requirements", "extras.txt")
    wheelhouse = ""
    if args.offline:
        wheelhouse = "--no-index --find-links=%s" % os.path.abspath(args.offline)
    common = [python, "-m", "pip", "install"]
    if wheelhouse:
        common += wheelhouse.split()
    _run([python, "-m", "pip", "install", "--upgrade", "pip", "wheel", "setuptools"])
    _run(common + ["-r", base])
    index = "" if args.offline else _torch_index(args)
    torch_packages = ["torch==2.7.1", "torchaudio==2.7.1", "torchvision==0.22.1"]
    if index:
        installed = _installed_torch_version(python)
        wanted = _torch_variant(index)
        if not installed:
            _run(common + ["--index-url", index] + torch_packages)
        elif wanted and wanted not in installed:
            print("torch %s presente: passo alla variante %s" % (installed, wanted), flush=True)
            _run(common + ["--force-reinstall", "--no-deps", "--index-url", index] + torch_packages)
        else:
            print("torch %s gia' presente" % installed, flush=True)
    _run(common + ["-r", runtime])
    if getattr(args, "no_training", False):
        print("Addestramento saltato (--no-training): niente matplotlib extra.", flush=True)
    else:
        _run(common + ["-r", training])
    _run(common + ["--no-deps", "-r", extras])
    _ensure_windows_root_pth(python)
    ensure_base_models(python)
    probe = verify(python)
    if not probe.get("engine_ok"):
        print("Avvertenza: motore incompleto.")
        print(json.dumps(probe, indent=2))
        return 1
    print("Runtime unificato pronto: %s" % python)
    return 0


def install_windows(args) -> int:
    python = _runtime_python()
    if python:
        if not _python_is_312(python):
            print("Il runtime in runtime/ non e' Python 3.12: rilancia setup.bat per ricreare il runtime unificato.")
            return 2
        return install_runtime_packages(python, args)
    if args.restore:
        archive = args.restore
        return _run(
            [
                sys.executable,
                os.path.join(ROOT, "tools", "restore_runtime_windows.py"),
                "--archive",
                archive,
                "--dest",
                "runtime",
            ]
        )
    print(
        "Nessun runtime trovato.\n"
        "Su Windows il runtime unificato (Python 3.12 + motore RVC 3.12 + TTS) si prepara con:\n"
        "  setup.bat\n"
        "In alternativa, con un archivio locale:\n"
        "  set RVC_RUNTIME_ZIP=percorso\\runtime.zip  &&  setup.bat\n"
        "Su macOS/Linux:  python tools/bootstrap.py --install"
    )
    return 2


def install_posix(args) -> int:
    python = _find_posix_python()
    if not python:
        print("Serve Python 3.12 (non 3.10/3.11): il runtime unificato usa torch 2.7, transformers 4.57 e RVC 3.12.")
        if sys.platform == "darwin":
            print("Installa Python 3.12 da https://www.python.org/downloads/ oppure usa l'app gia' pronta RVC-Portable-macOS.")
        else:
            print("Installa python3.12 (es. sudo apt install python3.12 python3.12-venv) e riprova.")
        return 2
    venv_python = os.path.join(RUNTIME_DIR, "bin", "python3")
    if not os.path.isfile(venv_python):
        _run([python, "-m", "venv", RUNTIME_DIR])
    return install_runtime_packages(venv_python, args)


def install_dev(args) -> int:
    if IS_WINDOWS:
        runtime = _runtime_python()
        if not runtime:
            print("Runtime mancante: impossibile installare gli strumenti di sviluppo.")
            return 2
        os.makedirs(DEV_TARGET, exist_ok=True)
        _run(
            [
                runtime,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--disable-pip-version-check",
                "--target",
                DEV_TARGET,
                "pytest==7.4.4",
                "ruff==0.6.9",
            ]
        )
        with open(DEV_PTH, "w", encoding="ascii") as handle:
            handle.write("../../../.dev/site-packages\n")
        print("Strumenti di sviluppo installati in .dev/site-packages")
        return 0
    venv_python = _runtime_python()
    if not venv_python:
        print("Esegui prima --install.")
        return 2
    _run([venv_python, "-m", "pip", "install", "-r", os.path.join(ROOT, "requirements", "dev.txt")])
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Setup/verifica ambiente RVC Portable")
    parser.add_argument("--check", action="store_true", help="solo verifica (default)")
    parser.add_argument("--json", action="store_true", help="output JSON")
    parser.add_argument("--install", action="store_true", help="installa/configura l'ambiente")
    parser.add_argument(
        "--profile",
        choices=("auto", "cpu", "cuda118", "cuda128", "mps"),
        default="auto",
        help="profilo acceleratore: CPU, CUDA 11.8, CUDA 12.8 (RTX 50/Hopper), MPS (macOS), auto",
    )
    parser.add_argument(
        "--no-training",
        action="store_true",
        help="non installare i pacchetti solo-training (matplotlib)",
    )
    parser.add_argument("--offline", default=None, help="wheelhouse locale per install offline")
    parser.add_argument("--restore", default=None, help="archivio storico da cui ripristinare runtime (Windows)")
    parser.add_argument("--dev", action="store_true", help="installa pytest/ruff per lo sviluppo")
    args = parser.parse_args(argv)

    if args.dev:
        return install_dev(args)
    if args.install:
        _validate_profile(args.profile)
        return install_windows(args) if IS_WINDOWS else install_posix(args)
    return check(json_output=args.json)


if __name__ == "__main__":
    sys.exit(main())
