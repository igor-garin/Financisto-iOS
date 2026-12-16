#!/usr/bin/env python3
"""Checks every translation against the English source. Missing entries are allowed: the app falls
back to English for them. Before a release, `--complete` also requires every language to have every
string.

    uv run tools/validate.py
    uv run tools/validate.py --complete
"""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

from l10n import FILES, ROOT, FormatError, placeholders, read_json

STATUSES = {"machine", "human"}
LANGUAGE_FIELDS = {"english", "native", "plurals"}
ENTRY_FIELDS = {"text", "source", "status"}

# SwiftUI renders Markdown in its text, so these would be live in the app.
_LINK_OR_MARKUP = re.compile(r"https?://|www\.|<[a-zA-Z/!]|\]\(|\*\*|`|[\w.+-]+@[\w-]+\.\w+")

_MIN_LENGTH_LIMIT = 60
_LENGTH_FACTOR = 4

CATEGORY_PREFIX = "category."


def check(root: Path = ROOT) -> list[str]:
    """Every problem in the repo, as one line each. An empty list means it's valid."""
    languages_path = root / "languages.json"
    try:
        languages = read_json(languages_path)
    except (OSError, ValueError) as error:
        return [f"languages.json: {error}"]

    errors = _check_languages(languages) + _check_glossaries(root, languages)
    folder = root / "translations"
    if not folder.exists():
        return errors

    sources = {}
    for file in FILES:
        path = root / "source" / file
        sources[file] = read_json(path) if path.exists() else {}

    for language_folder in sorted(path for path in folder.iterdir() if not path.name.startswith(".")):
        language = language_folder.name
        if language not in languages:
            errors.append(f"translations/{language}: not in languages.json")
            continue
        plurals = set(languages[language].get("plurals", []))
        for path in sorted(item for item in language_folder.iterdir() if not item.name.startswith(".")):
            where = f"translations/{language}/{path.name}"
            if path.name not in FILES:
                errors.append(f"{where}: unknown file, expected one of {sorted(FILES)}")
                continue
            errors += _check_file(path, where, sources[path.name], plurals)
    return errors


def _check_languages(languages) -> list[str]:
    errors = []
    for code, language in languages.items():
        for field in sorted(LANGUAGE_FIELDS - set(language)):
            errors.append(f"languages.json: {code}: missing {field}")
        if "other" not in language.get("plurals", ["other"]):
            errors.append(f"languages.json: {code}: plurals must include other")
    return errors


def _check_glossaries(root: Path, languages) -> list[str]:
    errors = []
    for path in sorted((root / "glossary").glob("*.json")):
        where = f"glossary/{path.name}"
        if path.stem not in languages:
            errors.append(f"{where}: not in languages.json")
            continue
        try:
            glossary = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            errors.append(f"{where}: not valid JSON: {error}")
            continue
        for field in ("style", "terms"):
            if field not in glossary:
                errors.append(f"{where}: missing {field}")
        for term, entry in glossary.get("terms", {}).items():
            if not entry.get("translation"):
                errors.append(f"{where}: {term!r}: needs a translation")
    return errors


def _check_file(path: Path, where: str, source: dict, plurals: set[str]) -> list[str]:
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [f"{where}: not valid JSON: {error}"]

    errors = []
    for key, entry in entries.items():
        if key not in source:
            errors.append(f"{where}: {key!r}: unknown key")
        elif problem := check_entry(entry, source[key]["text"], plurals):
            errors.append(f"{where}: {key!r}: {problem}")
    return errors + _check_category_titles(entries, where)


def _check_category_titles(entries: dict, where: str) -> list[str]:
    """Default category titles must differ, because pickers show a title without its parent."""
    errors = []
    seen: dict[str, str] = {}
    for key in sorted(k for k in entries if k.startswith(CATEGORY_PREFIX)):
        text = entries[key].get("text") if isinstance(entries[key], dict) else None
        if not isinstance(text, str):
            continue
        title = text.strip().casefold()
        if title in seen:
            errors.append(f"{where}: {key!r}: same title as {seen[title]!r}")
        else:
            seen[title] = key
    return errors


def check_entry(entry, english, plurals: set[str]) -> str | None:
    """What's wrong with one translation entry, or None if it's valid."""
    if not isinstance(entry, dict) or set(entry) != ENTRY_FIELDS:
        return f"needs exactly the fields {sorted(ENTRY_FIELDS)}"
    if entry["status"] not in STATUSES:
        return f"status must be one of {sorted(STATUSES)}"
    if entry["source"] != english:
        return "stale: the English changed, so this needs translating again"

    text = entry["text"]
    if isinstance(english, dict):
        if not isinstance(text, dict):
            return f"needs the plural forms {sorted(plurals)}"
        if set(text) != plurals:
            return f"needs exactly the plural forms {sorted(plurals)}, has {sorted(text)}"
        for category, form in sorted(text.items()):
            if problem := _check_text(form, english["other"]):
                return f"{category}: {problem}"
        return None
    if not isinstance(text, str):
        return "not a plural: text must be a single string"
    return _check_text(text, english)


def _check_text(text, english: str) -> str | None:
    if not isinstance(text, str) or not text.strip():
        return "empty"
    if text != text.strip():
        return "starts or ends with whitespace"
    if any(unicodedata.category(character) in {"Cc", "Cf"} and character not in english for character in text):
        return "contains an invisible or control character"

    try:
        found = placeholders(text)
    except FormatError as error:
        return f"bad format: {error}"
    expected = placeholders(english)
    if found != expected:
        return f"placeholder mismatch: English has {_describe(expected)}, this has {_describe(found)}"

    if _LINK_OR_MARKUP.search(text) and not _LINK_OR_MARKUP.search(english):
        return "adds a link or markup that the English doesn't have"
    limit = max(_MIN_LENGTH_LIMIT, _LENGTH_FACTOR * len(english))
    if len(text) > limit:
        return f"too long: {len(text)} characters, the limit here is {limit}"
    return None


def _describe(arguments: dict[int, str]) -> str:
    return ", ".join(f"%{position}${kind}" for position, kind in sorted(arguments.items())) or "none"


def incomplete(root: Path = ROOT) -> list[str]:
    """Every language file that lacks a source string, as one line each. Empty: the release can ship
    every language in full."""
    problems = []
    for language in sorted(read_json(root / "languages.json")):
        for file in sorted(FILES):
            source_path = root / "source" / file
            if not source_path.exists():
                continue
            path = root / "translations" / language / file
            translated = read_json(path) if path.exists() else {}
            missing = [key for key in read_json(source_path) if key not in translated]
            if missing:
                shown = ", ".join(repr(key) for key in missing[:3]) + (", …" if len(missing) > 3 else "")
                count = f"{len(missing)} string{'' if len(missing) == 1 else 's'}"
                problems.append(f"translations/{language}/{file}: {count} missing: {shown}")
    return problems


def _coverage(root: Path) -> list[str]:
    total = sum(len(read_json(root / "source" / file)) for file in FILES if (root / "source" / file).exists())
    lines = []
    for code in sorted(read_json(root / "languages.json")):
        statuses = {"machine": 0, "human": 0}
        for file in FILES:
            path = root / "translations" / code / file
            if path.exists():
                for entry in read_json(path).values():
                    statuses[entry["status"]] += 1
        done = sum(statuses.values())
        lines.append(f"  {code:8} {done:4}/{total}  ({statuses['human']} reviewed by people)")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--complete", action="store_true", help="also require every language to have every string")
    complete = parser.parse_args().complete
    errors = check()
    if complete and not errors:
        errors = incomplete()
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        print(f"{len(errors)} problem(s)", file=sys.stderr)
        return 1
    print("Valid. Coverage:")
    print("\n".join(_coverage(ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
