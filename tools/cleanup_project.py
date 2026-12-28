"""Pulizia controllata del progetto: sposta gli artefatti non più necessari in da_eliminare/.

Uso:
    python tools/cleanup_project.py --dry-run     # mostra cosa sposterebbe (default)
    python tools/cleanup_project.py --apply       # sposta davvero
    python tools/cleanup_project.py --apply --purge  # elimina davvero (niente quarantena)
    python tools/cleanup_project.py --report      # solo spazio occupato
    python tools/cleanup_project.py --external    # mostra anche i residui esterni (WSL, temp)
    python tools/cleanup_project.py --apply --external --clean-external  # pulisce i temp di test
    python tools/cleanup_project.py --compact-wsl Ubuntu-K-Drive         # ferma WSL e compatta il VHDX

Non tocca mai Modelli/, Progetto/, runtime/, Reaper/portable/ e data/state/.
La cartella da_eliminare/ è in .gitignore: puoi svuotarla quando vuoi.
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import stat
import subprocess
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUARANTINE = os.path.join(ROOT, "da_eliminare")

# Percorsi generati da test, cache o build locali: rigenerabili, non servono al repo.
CANDIDATES = [
    ("test-artifacts", "data/training/_smoke"),
    ("test-artifacts", "data/training/_smoke312"),
    ("test-artifacts", "data/training/_apitest"),
    ("test-artifacts", "data/training/jobs"),
    ("test-artifacts", "data/tmp"),
    ("test-artifacts", "data/cache"),
    ("browser-profile", "data/browser"),
    ("dist-old", "dist/RVC-Portable-3.0.0-linux-x86_64.tar.gz"),
    ("dist-old", "dist/RVC-Portable-3.0.0-macos.tar.gz"),
    ("dist-old", "dist/RVC-Portable-3.0.0-windows-x64.zip"),
    # Il runtime Windows 3.0.0 e' pubblicato su GitHub (release runtime-v3.0.0):
    # tenerlo qui occupa ~3,6 GB inutili.
    ("dist-runtime", "dist/RVC-Portable-runtime-windows-py39-cu118.zip.001"),
    ("dist-runtime", "dist/RVC-Portable-runtime-windows-py39-cu118.zip.002"),
    ("dist-runtime", "dist/RVC-Portable-runtime-windows-py312-cu118.zip"),
    ("dist-runtime", "dist/RVC-Portable-runtime-windows-py312-cu118.zip.001"),
    ("dist-runtime", "dist/RVC-Portable-runtime-windows-py312-cu118.zip.002"),
    ("dist-runtime", "dist/RVC-Portable-macOS-arm64.zip"),
    ("dist-build", "dist/macos-build-arm64"),
    ("dist-build", "dist/macos-build-x86_64"),
    ("old-runtime", "runtime-py39-backup"),
    ("old-runtime", "runtime312"),
    ("old-runtime", "runtime-unified"),
    ("caches", ".pytest_cache"),
    ("caches", ".ruff_cache"),
]

PROTECTED = [
    "Modelli",
    "models",
    "Progetto",
    "runtime",
    "Reaper/portable",
    "data/state",
    "app",
    "web",
    "tools",
    "tests",
    "docs",
]


def _size(path: str) -> int:
    if os.path.isfile(path):
        return os.path.getsize(path)
    total = 0
    for base, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return "%.1f %s" % (value, unit)
        value /= 1024.0
    return "%.1f GB" % value


def _remove_path(path: str) -> None:
    """Rimuove file/cartelle anche se hanno l'attributo sola lettura (es. .git)."""
    if not os.path.isdir(path):
        os.chmod(path, stat.S_IWRITE)
        os.remove(path)
        return
    for base, dirs, names in os.walk(path):
        for name in names:
            try:
                os.chmod(os.path.join(base, name), stat.S_IWRITE)
            except OSError:
                pass
        for name in dirs:
            try:
                os.chmod(os.path.join(base, name), stat.S_IWRITE)
            except OSError:
                pass
    shutil.rmtree(path)


def _is_protected(relative: str) -> bool:
    relative = relative.replace("\\", "/")
    for entry in PROTECTED:
        if relative == entry or relative.startswith(entry + "/"):
            return True
    return False


def _destination(category: str, relative: str) -> str:
    name = os.path.basename(relative.rstrip("/\\"))
    target_dir = os.path.join(QUARANTINE, category)
    target = os.path.join(target_dir, name)
    if os.path.exists(target):
        target = os.path.join(target_dir, "%s-%s" % (name, time.strftime("%Y%m%d-%H%M%S")))
    return target


def scan() -> list:
    items = []
    for category, relative in CANDIDATES:
        path = os.path.join(ROOT, relative)
        if not os.path.exists(path):
            continue
        if _is_protected(relative):
            continue
        items.append((category, relative, path, _size(path)))
    return items


def _decode_path(path: str) -> str:
    return path[4:] if path.startswith("\\\\?\\") else path


def wsl_vhdx_files() -> list:
    """Elenco (distro, percorso VHDX) letto dal registro di Windows, senza avviare WSL."""
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []
    found = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Lxss") as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                guid = winreg.EnumKey(root, index)
                try:
                    with winreg.OpenKey(root, guid) as key:
                        name = winreg.QueryValueEx(key, "DistributionName")[0]
                        base = winreg.QueryValueEx(key, "BasePath")[0]
                except OSError:
                    continue
                path = os.path.join(_decode_path(str(base)), "ext4.vhdx")
                if os.path.isfile(path):
                    found.append((str(name), path))
    except OSError:
        return []
    return found


def external_items() -> list:
    items = []
    for path in sorted(glob.glob(os.path.join(tempfile.gettempdir(), "pytest-of-*"))):
        items.append(("temp-pytest", path, _size(path)))
    for name, path in wsl_vhdx_files():
        items.append(("wsl-vhdx", "%s (%s)" % (path, name), _size(path)))
    return items


def _compact_wsl(distro: str) -> int:
    if os.name != "nt" or not shutil.which("wsl"):
        print("Comando disponibile solo su Windows con WSL installato.")
        return 1
    distros = wsl_vhdx_files()
    if not distros:
        print("Nessuna distribuzione WSL con ext4.vhdx trovata.")
        return 1
    if not distro:
        distro = next((name for name, _path in distros if not name.lower().startswith("docker")), "")
    target = next(((name, path) for name, path in distros if name.lower() == distro.lower()), None)
    if target is None:
        print("Distribuzione WSL non trovata: %s (disponibili: %s)" % (distro, ", ".join(n for n, _ in distros)))
        return 1
    name, path = target
    before = _size(path)
    print("WSL %s: %s prima di compattare" % (name, _human(before)))
    env = dict(os.environ, WSL_UTF8="1")
    subprocess.run(["wsl", "--shutdown"], env=env, check=False)
    time.sleep(2)
    completed = subprocess.run(["wsl", "--manage", name, "--compact"], env=env, check=False)
    subprocess.run(["wsl", "--shutdown"], env=env, check=False)
    after = _size(path)
    print("WSL %s: %s dopo la compattazione (risparmiati %s)" % (name, _human(after), _human(max(0, before - after))))
    return completed.returncode


def report(external: bool = False) -> None:
    print("Spazio per cartella (solo quelle pesanti):")
    for name in ("runtime", "Modelli", "models", "dist", "data", "Reaper", "da_eliminare", ".dev"):
        path = os.path.join(ROOT, name)
        if os.path.exists(path):
            print("  %-14s %s" % (name, _human(_size(path))))
    print("\nQuarantena: %s" % _human(_size(QUARANTINE)))
    if external:
        items = external_items()
        print("\nResidui esterni al progetto:")
        if not items:
            print("  nessuno")
        for category, name, size in items:
            print("  %-16s %-58s %s" % (category, name, _human(size)))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Pulizia controllata del progetto")
    parser.add_argument("--apply", action="store_true", help="sposta davvero in da_eliminare/")
    parser.add_argument("--dry-run", action="store_true", help="mostra solo il piano (default)")
    parser.add_argument("--purge", action="store_true", help="con --apply elimina definitivamente invece di spostare")
    parser.add_argument("--report", action="store_true", help="solo report dello spazio")
    parser.add_argument("--external", action="store_true", help="mostra anche i residui esterni (WSL, temp)")
    parser.add_argument("--clean-external", action="store_true", help="pulisce i temporanei pytest (con --apply)")
    parser.add_argument("--compact-wsl", nargs="?", const="", metavar="DISTRO", help="ferma WSL e compatta il VHDX")
    args = parser.parse_args(argv)

    if args.report:
        report(external=args.external)
        return 0

    items = scan()
    external = external_items() if (args.external or args.clean_external) else []
    if not items and not external:
        if args.compact_wsl is not None:
            return _compact_wsl(args.compact_wsl)
        print("Niente da spostare: progetto gia' pulito.")
        report(external=args.external)
        return 0

    total = sum(item[3] for item in items)
    print("Piano di pulizia (%s da spostare in da_eliminare/):" % _human(total))
    for category, relative, _path, size in items:
        print("  %-16s %-58s %s" % (category, relative, _human(size)))
    if external:
        print("\nResidui esterni:")
        for category, name, size in external:
            print("  %-16s %-58s %s" % (category, name, _human(size)))

    if not args.apply and args.compact_wsl is None:
        print("\nDry-run: usa --apply per eseguire.")
        return 0

    if args.apply:
        moved = 0
        for category, relative, path, _size_value in items:
            try:
                if args.purge:
                    _remove_path(path)
                    print("eliminato: %s" % relative)
                else:
                    target = _destination(category, relative)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.move(path, target)
                    print("spostato: %s -> %s" % (relative, os.path.relpath(target, ROOT)))
                moved += 1
            except OSError as exc:
                print("ERRORE su %s: %s" % (relative, exc))

        if args.clean_external:
            for category, name, _size_value in external:
                if category != "temp-pytest":
                    continue
                try:
                    shutil.rmtree(name)
                    print("eliminato temporaneo: %s" % name)
                except OSError as exc:
                    print("ERRORE su %s: %s" % (name, exc))

        print("\nElementi gestiti: %d. Quarantena: %s" % (moved, _human(_size(QUARANTINE))))
        print("Quando sei sicuro puoi svuotare da_eliminare/ (non e' versionata).")
        report(external=args.external)

    if args.compact_wsl is not None:
        code = _compact_wsl(args.compact_wsl)
        if code != 0:
            return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
