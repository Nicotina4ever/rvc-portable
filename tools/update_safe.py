"""Aggiornamento sicuro di RVC Portable con manifest, backup e rollback.

    python tools/update_safe.py --build-manifest dist/update-manifest.json
    python tools/update_safe.py --apply update.zip --manifest update-manifest.json --sha256 <hash>
    python tools/update_safe.py --rollback
"""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import __version__  # noqa: E402
from app.updates import UpdateError, apply_update, build_manifest, rollback_update, sha256_file  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Aggiornamento RVC Portable con verifica e rollback")
    parser.add_argument("--root", default=ROOT, help="cartella installazione")
    parser.add_argument("--build-manifest", default="", help="scrive il manifest dei file aggiornabili")
    parser.add_argument("--version", default=__version__, help="versione del manifest")
    parser.add_argument("--remove", action="append", default=[], help="file da rimuovere col prossimo aggiornamento")
    parser.add_argument("--apply", default="", help="archivio ZIP di aggiornamento")
    parser.add_argument("--manifest", default="", help="manifest JSON del pacchetto")
    parser.add_argument("--sha256", default="", help="SHA-256 atteso dell'archivio")
    parser.add_argument("--rollback", action="store_true", help="annulla l'ultimo aggiornamento")
    parser.add_argument("--rollback-dir", default="", help="cartella di rollback specifica")
    args = parser.parse_args(argv)
    try:
        if args.build_manifest:
            manifest = build_manifest(args.root, args.version, args.remove)
            os.makedirs(os.path.dirname(os.path.abspath(args.build_manifest)), exist_ok=True)
            with open(args.build_manifest, "w", encoding="utf-8") as handle:
                json.dump(manifest, handle, ensure_ascii=False, indent=2)
            print("Manifest: %d file, versione %s" % (len(manifest["files"]), args.version))
            return 0
        if args.apply:
            if not args.manifest:
                raise UpdateError("Serve --manifest per applicare un aggiornamento", "update_manifest_missing")
            result = apply_update(args.apply, args.manifest, args.root, args.sha256)
            print("Applicati %d file, rimossi %d. Versione %s. Rollback: %s" % (
                result["applied"], result["removed"], result["version"], result["rollback_dir"]))
            print("SHA archivio: " + sha256_file(args.apply))
            return 0
        if args.rollback:
            result = rollback_update(args.root, args.rollback_dir)
            print("Ripristinati %d file. Versione %s." % (result["restored"], result["version"]))
            return 0
        parser.print_help()
        return 0
    except UpdateError as exc:
        print("Errore [%s]: %s" % (exc.code, exc.message), file=sys.stderr)
        return 2
    except OSError as exc:
        print("Errore filesystem: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
