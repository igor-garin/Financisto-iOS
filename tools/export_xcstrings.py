#!/usr/bin/env python3
"""Maintainer tool: writes source/ from the app's String Catalogs, and drops translations of strings
the app no longer has.

    uv run tools/export_xcstrings.py --catalogs <folder> [--screens <file>] [--check]

--screens names a JSON file of key -> screens the string appears on. --check changes nothing and
exits 1 if source/ is out of date.
"""

import argparse
import sys
from pathlib import Path

from l10n import FILES, ROOT, read_json, source_strings, write_json


def _build(catalogs: Path, screens: Path | None) -> dict[str, dict]:
    built = {file: source_strings(read_json(catalogs / catalog)) for file, catalog in FILES.items()}
    if screens:
        for key, names in read_json(screens).items():
            if key in built["app.json"]:
                built["app.json"][key]["screens"] = sorted(names)
    return built


def export(root: Path, catalogs: Path, screens: Path | None = None) -> None:
    for file, strings in _build(catalogs, screens).items():
        write_json(root / "source" / file, strings)
        for path in sorted((root / "translations").glob(f"*/{file}")):
            entries = read_json(path)
            kept = {key: entry for key, entry in entries.items() if key in strings}
            if len(kept) != len(entries):
                write_json(path, kept)


def is_current(root: Path, catalogs: Path, screens: Path | None = None) -> bool:
    for file, strings in _build(catalogs, screens).items():
        path = root / "source" / file
        if not path.exists() or read_json(path) != strings:
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogs", type=Path, required=True)
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if args.check:
        if is_current(ROOT, args.catalogs, args.screens):
            print("source/ matches the catalogs.")
            return 0
        print("source/ is out of date: run the export.", file=sys.stderr)
        return 1

    export(ROOT, args.catalogs, args.screens)
    print("Exported source/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
