"""Installa i componenti richiesti (usato da setup.bat e a mano)."""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.components import ComponentError, ComponentService
from app.paths import AppPaths
from app.settings import SettingsManager


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Installa o verifica componenti RVC Portable")
    parser.add_argument(
        "--component",
        action="append",
        default=[],
        help="id componente (ripetibile); default: tutti i componenti richiesti",
    )
    parser.add_argument("--remove", action="append", default=[], help="rimuove i componenti indicati")
    parser.add_argument("--list", action="store_true", help="elenca stato e dimensione")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--adopt", action="store_true", help="registra file gia' presenti e verificati")
    args = parser.parse_args(argv)

    paths = AppPaths.create()
    manager = SettingsManager(paths)
    manager.load()
    service = ComponentService(paths, manager.settings)

    if args.remove:
        for component_id in args.remove:
            try:
                result = service.remove(component_id)
            except ComponentError as exc:
                print("ERRORE %s: %s" % (component_id, exc.message), file=sys.stderr)
                return 1
            if not args.quiet:
                print("rimosso %s: %.1f MB liberati" % (component_id, result.get("freed_bytes", 0) / 1048576.0))
        return 0

    if args.list:
        for item in service.list_components():
            print(
                "%-34s %-10s %7.1f MB%s"
                % (
                    item["id"],
                    item["status"],
                    item["size_bytes"] / 1048576.0,
                    " (richiesto)" if item["required"] else "",
                )
            )
        return 0

    ids = args.component or [item["id"] for item in service.list_components() if item["required"]]
    failed = 0
    for component_id in ids:
        try:
            before = service.status(component_id)
            if before["installed"]:
                if not args.quiet:
                    print("%s: gia' installato" % component_id)
                continue
            if args.adopt:
                service.adopt(component_id)
                if not args.quiet:
                    print("%s: registrato" % component_id)
                continue
            if not args.quiet:
                print("installazione %s (%.1f MB)..." % (component_id, before["size_bytes"] / 1048576.0))
            service.ensure_sync(component_id)
            if not args.quiet:
                print("%s: installato" % component_id)
        except ComponentError as exc:
            failed += 1
            print("%s: %s" % (component_id, exc.message), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
