#!/usr/bin/env python3
"""Maintainer tool: writes translations/ into the app's String Catalogs.

    uv run tools/import_xcstrings.py --catalogs <folder> [--version-file <file>]

The repo decides what each catalog holds: a translation it no longer has leaves the catalog too.
--version-file records the commit imported from.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from l10n import FILES, ROOT, SOURCE_LANGUAGE, read_json, source_strings, write_catalog
from validate import check


class ImportRefused(Exception):
    pass


def import_translations(root: Path, catalogs: Path, version_file: Path | None = None) -> None:
    errors = check(root)
    if errors:
        raise ImportRefused("\n".join(errors))

    # Translations of older English must not reach the app as if they matched the current text.
    loaded = {file: read_json(catalogs / catalog) for file, catalog in FILES.items()}
    for file, catalog in loaded.items():
        current = {key: item["text"] for key, item in source_strings(catalog).items()}
        recorded = {key: item["text"] for key, item in read_json(root / "source" / file).items()}
        if current != recorded:
            raise ImportRefused(f"source/{file} doesn't match the catalog: run the export first")

    for file, catalog in loaded.items():
        for entry in catalog["strings"].values():
            _clear_translations(entry)
        for path in sorted((root / "translations").glob(f"*/{file}")):
            language = path.parent.name
            for key, translation in read_json(path).items():
                entry = catalog["strings"][key]
                entry.setdefault("localizations", {})[language] = _localization(translation["text"])
        write_catalog(catalogs / FILES[file], catalog)

    if version_file:
        version_file.parent.mkdir(parents=True, exist_ok=True)
        version_file.write_text(_version(root) + "\n", encoding="utf-8")


def _clear_translations(entry: dict) -> None:
    localizations = entry.get("localizations")
    if localizations is None:
        return
    for language in [language for language in localizations if language != SOURCE_LANGUAGE]:
        del localizations[language]
    if not localizations:
        del entry["localizations"]


def _unit(text: str) -> dict:
    return {"stringUnit": {"state": "translated", "value": text}}


def _localization(text: str | dict[str, str]) -> dict:
    if isinstance(text, str):
        return _unit(text)
    return {"variations": {"plural": {category: _unit(form) for category, form in text.items()}}}


def _git(root: Path, *args: str) -> str | None:
    # The ceiling stops a folder that isn't a repo from reporting an enclosing repo's commit.
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        env={**os.environ, "GIT_CEILING_DIRECTORIES": str(root.parent)},
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def _version(root: Path) -> str:
    head = _git(root, "rev-parse", "--short=12", "HEAD")
    if head is None:
        return "uncommitted"
    return f"{head}-dirty" if _git(root, "status", "--porcelain") else head


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogs", type=Path, required=True)
    parser.add_argument("--version-file", type=Path)
    args = parser.parse_args()
    try:
        import_translations(ROOT, args.catalogs, args.version_file)
    except ImportRefused as refused:
        print(refused, file=sys.stderr)
        return 1
    print("Imported translations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
