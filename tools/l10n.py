"""What the other tools share: file locations, JSON layouts and format placeholders."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# This repo's file name -> the app's String Catalog.
FILES = {"app.json": "Localizable.xcstrings", "infoplist.json": "InfoPlist.xcstrings"}

SOURCE_LANGUAGE = "en"

MODEL = "claude-opus-5-5"

_PLACEHOLDER = re.compile(
    r"%(?:(?P<position>\d+)\$)?(?P<type>[-+#0]*\d*(?:\.\d+)?(?:hh|h|ll|l|q|z|t|j)?[@dDiuUxXoOfFeEgGaAcCsSp])"
)


class FormatError(ValueError):
    pass


def placeholders(text: str) -> dict[int, str]:
    """The arguments a format string reads, as position -> type. `%@ %lld` and `%2$lld %1$@` are equal."""
    text = text.replace("%%", "")
    found = list(_PLACEHOLDER.finditer(text))
    if "%" in _PLACEHOLDER.sub("", text):
        raise FormatError("a lone % (write %% for a percent sign)")

    positional = [match for match in found if match["position"]]
    if positional and len(positional) != len(found):
        raise FormatError("mixes %1$@ and %@ styles")

    result: dict[int, str] = {}
    for number, match in enumerate(found, start=1):
        position = int(match["position"]) if match["position"] else number
        if result.setdefault(position, match["type"]) != match["type"]:
            raise FormatError(f"argument {position} is used with two types")
    return result


def placeholder_tokens(text: str) -> list[str]:
    """The placeholders as written, once each, in argument order."""
    counted = text.replace("%%", "")
    tokens: dict[int, str] = {}
    for number, match in enumerate(_PLACEHOLDER.finditer(counted), start=1):
        tokens.setdefault(int(match["position"]) if match["position"] else number, match[0])
    return [tokens[position] for position in sorted(tokens)]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_catalog(path: Path, catalog) -> None:
    """The layout Xcode writes, so its builds and these tools don't reformat each other's output."""
    text = json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True, separators=(",", " : "))
    path.write_text(text + "\n", encoding="utf-8")


def source_strings(catalog) -> dict[str, dict]:
    """What needs translating in a catalog: key -> English text, comment and placeholders."""
    result = {}
    for key, entry in catalog["strings"].items():
        if entry.get("shouldTranslate") is False:
            continue
        item = {"text": _english(key, entry)}
        if "comment" in entry:
            item["comment"] = entry["comment"]
        fullest = item["text"]["other"] if isinstance(item["text"], dict) else item["text"]
        if tokens := placeholder_tokens(fullest):
            item["placeholders"] = tokens
        result[key] = item
    return result


def _english(key: str, entry) -> str | dict[str, str]:
    unit = entry.get("localizations", {}).get(SOURCE_LANGUAGE)
    if unit is None:
        return key
    if "stringUnit" in unit:
        return unit["stringUnit"]["value"]
    return {category: form["stringUnit"]["value"] for category, form in unit["variations"]["plural"].items()}


def message_json(message) -> dict | None:
    """The JSON a structured-output message holds, or None if the model didn't finish its answer."""
    if message.stop_reason != "end_turn":
        return None
    text = next((block.text for block in message.content if block.type == "text"), None)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None
