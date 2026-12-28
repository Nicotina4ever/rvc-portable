#!/usr/bin/env bash
# Costruisce RVC Portable.app per macOS (Apple Silicon) con il runtime unificato.
#
# Va eseguito su macOS (o in GitHub Actions). Scarica una CPython 3.12 portabile
# (python-build-standalone), installa requirements/base + runtime + extras
# (torch 2.7, transformers 4.57, RVC 3.12, TTS), scarica gli asset RVC 3.12,
# impacchetta l'app con Info.plist e la firma ad-hoc.
#
#   ./tools/build_macos_bundle.sh [arm64]
#
# Output: dist/RVC-Portable-macOS-arm64.zip
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

ARCH="${1:-$(uname -m)}"
case "$ARCH" in
    arm64|aarch64) PBS_ARCH="aarch64"; ARCH="arm64" ;;
    x86_64) echo "Il runtime unificato usa torch 2.7.1, disponibile per macOS solo su Apple Silicon (arm64)." >&2; exit 2 ;;
    *) echo "Architettura non supportata: $ARCH" >&2; exit 2 ;;
esac
if [ "$(uname -s)" != "Darwin" ]; then
    echo "Questo script va eseguito su macOS (o in GitHub Actions)." >&2
    exit 2
fi
if [ "$(uname -m)" != "arm64" ]; then
    echo "Richiesta build arm64 su host $(uname -m): servono un Mac Apple Silicon o un runner arm64." >&2
    exit 2
fi

VERSION="$(python3 -c "import re; print(re.search(r'\"([0-9][0-9.]*)\"', open('app/__init__.py', encoding='utf-8').read()).group(1))")"
BUILD="dist/macos-build-$ARCH"
rm -rf "$BUILD"
mkdir -p "$BUILD" dist

echo "== Runtime Python 3.12 portabile ($ARCH) =="
PY_URL="${RVC_PBS_URL:-}"
if [ -z "$PY_URL" ]; then
    PBS_TAG="${RVC_PBS_TAG:-}"
    python3 - "$PBS_ARCH" "$PBS_TAG" > "$BUILD/pbs-url.txt" <<'PY'
import json
import sys
import urllib.request

arch = sys.argv[1]
tag = sys.argv[2].strip()
base = "https://api.github.com/repos/astral-sh/python-build-standalone/releases"
url = base + ("/tags/%s" % tag if tag else "/latest")
with urllib.request.urlopen(url, timeout=60) as resp:
    data = json.load(resp)
for asset in data.get("assets", []):
    name = asset["name"]
    if "cpython-3.12." in name and ("-%s-apple-darwin-install_only.tar.gz" % arch) in name:
        print(asset["browser_download_url"])
        break
PY
    PY_URL="$(cat "$BUILD/pbs-url.txt")"
fi
if [ -z "$PY_URL" ]; then
    echo "Nessuna distribuzione Python 3.12 trovata per $ARCH (imposta RVC_PBS_URL)." >&2
    exit 1
fi
echo "  $PY_URL"
curl -fsSL "$PY_URL" -o "$BUILD/python.tar.gz"
mkdir -p "$BUILD/pyextract"
tar -xzf "$BUILD/python.tar.gz" -C "$BUILD/pyextract"
mv "$BUILD/pyextract/python" "$BUILD/runtime"
PY="$BUILD/runtime/bin/python3"
"$PY" --version

export PIP_DISABLE_PIP_VERSION_CHECK=1
export MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-12.0}"
"$PY" -m ensurepip --upgrade >/dev/null 2>&1 || true
"$PY" -m pip install --upgrade pip wheel setuptools
"$PY" -m pip install -r requirements/base.txt
"$PY" -m pip install -r requirements/runtime.txt
"$PY" -m pip install -r requirements/training.txt
"$PY" -m pip install --no-deps -r requirements/extras.txt
# chatterbox-tts dichiara pin interni piu' vecchi (torch 2.6, transformers 4.46): non bloccanti.
"$PY" -m pip check || true

echo "== App bundle =="
APP="$BUILD/RVC Portable.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
mv "$BUILD/runtime" "$APP/Contents/Resources/runtime"
for item in app web locales docs tools requirements launch.py README.md CHANGELOG.md; do
    if [ -e "$item" ]; then
        cp -R "$item" "$APP/Contents/Resources/"
    fi
done
mkdir -p "$APP/Contents/Resources/Modelli" "$APP/Contents/Resources/Progetto" \
         "$APP/Contents/Resources/data" "$APP/Contents/Resources/models/rvc312-base"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>it</string>
    <key>CFBundleDisplayName</key><string>RVC Portable</string>
    <key>CFBundleExecutable</key><string>RVC Portable</string>
    <key>CFBundleIdentifier</key><string>it.nltools.rvcportable</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleName</key><string>RVC Portable</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>${VERSION}</string>
    <key>CFBundleVersion</key><string>${VERSION}</string>
    <key>LSMinimumSystemVersion</key><string>12.0</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
cat > "$APP/Contents/MacOS/RVC Portable" <<'LAUNCH'
#!/bin/bash
set -euo pipefail
RES="$(cd "$(dirname "$0")/../Resources" && pwd)"
cd "$RES"
if [ ! -x "$RES/runtime/bin/python3" ]; then
    osascript -e 'display alert "RVC Portable" message "Runtime incluso mancante: riscarica il pacchetto."' >/dev/null 2>&1 || true
    exit 1
fi
exec "$RES/runtime/bin/python3" launch.py "$@"
LAUNCH
chmod +x "$APP/Contents/MacOS/RVC Portable"
cat > "$APP/Contents/Resources/run-console.command" <<'CONSOLE'
#!/bin/bash
cd "$(dirname "$0")" || exit 1
exec ./runtime/bin/python3 launch.py --console "$@"
CONSOLE
chmod +x "$APP/Contents/Resources/run-console.command"

echo "== Asset RVC 3.12 (HuBERT/RMVPE) =="
(
    cd "$APP/Contents/Resources"
    RVC312_ASSETS_DIR="$PWD/models/rvc312-base" ./runtime/bin/python3 -B -c \
        "from app.rvc312.rvc312_assets import ensure_rvc_assets; print(ensure_rvc_assets())"
)

echo "== Smoke test =="
(
    cd "$APP/Contents/Resources"
    ./runtime/bin/python3 - <<'SMOKE'
import sys
sys.path.insert(0, ".")
import app  # noqa: F401
import torch, torchaudio, transformers, fastapi, soundfile, qwen_tts, chatterbox  # noqa: F401
from app.core import engine_rvc  # noqa: F401
from app.tts import engines  # noqa: F401
print("smoke ok: torch", torch.__version__, "| transformers", transformers.__version__,
      "| python", sys.version.split()[0])
SMOKE
)

if command -v codesign >/dev/null 2>&1; then
    echo "== Firma ad-hoc =="
    codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || echo "  firma ad-hoc non riuscita (non bloccante)"
fi

echo "== Zip =="
OUT="dist/RVC-Portable-macOS-${ARCH}.zip"
rm -f "$OUT"
ditto -c -k --sequesterRsrc --keepParent "$APP" "$OUT"
ls -lh "$OUT"
echo "Pronto: $OUT"
