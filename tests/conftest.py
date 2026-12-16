import json
from pathlib import Path

import pytest

import l10n


def english(value):
    return {"en": {"stringUnit": {"state": "translated", "value": value}}}


def english_plural(**forms):
    plural = {category: {"stringUnit": {"state": "translated", "value": text}} for category, text in forms.items()}
    return {"en": {"variations": {"plural": plural}}}


LOCALIZABLE = {
    "sourceLanguage": "en",
    "version": "1.0",
    "strings": {
        "": {"shouldTranslate": False},
        "%@ -> %@": {"localizations": english("%1$@ -> %2$@"), "shouldTranslate": False},
        "Save": {},
        "Debug only": {"shouldTranslate": False},
        "Delete %@?": {"comment": "A confirmation; the argument is a title."},
        "Filter.status.all": {"comment": "Any status", "localizations": english("All")},
        "%@ on %@": {"localizations": english("%1$@ on %2$@")},
        "category.gifts.gifts": {"comment": "Presents bought", "localizations": english("Gifts")},
        "category.income.gifts": {"comment": "Money received", "localizations": english("Gifts Received")},
        "%lld items": {"localizations": english_plural(one="%lld item", other="%lld items")},
        "%@ for %lld times": {
            "localizations": english_plural(one="%1$@ for %2$lld time", other="%1$@ for %2$lld times"),
        },
    },
}

INFOPLIST = {
    "sourceLanguage": "en",
    "version": "1.0",
    "strings": {
        "NSCameraUsageDescription": {
            "comment": "Camera permission",
            "extractionState": "manual",
            "localizations": english("Uses the camera."),
        },
    },
}


class Workspace:
    """A translations repo and an app's catalogs, in temporary folders."""

    def __init__(self, base: Path):
        self.root = base / "repo"
        self.catalogs = base / "catalogs"
        self.root.mkdir()
        self.catalogs.mkdir()
        (self.root / "source").mkdir()
        (self.root / "languages.json").write_text(
            json.dumps(
                {
                    "ru": {"english": "Russian", "native": "Русский", "plurals": ["one", "few", "many", "other"]},
                    "de": {"english": "German", "native": "Deutsch", "plurals": ["one", "other"]},
                    "ko": {"english": "Korean", "native": "한국어", "plurals": ["other"]},
                }
            ),
            encoding="utf-8",
        )
        l10n.write_catalog(self.catalogs / "Localizable.xcstrings", LOCALIZABLE)
        l10n.write_catalog(self.catalogs / "InfoPlist.xcstrings", INFOPLIST)

    def catalog_bytes(self):
        return {path.name: path.read_bytes() for path in sorted(self.catalogs.iterdir())}

    def catalog(self, name="Localizable.xcstrings"):
        return json.loads((self.catalogs / name).read_text(encoding="utf-8"))

    def translate(self, language, entries, file="app.json"):
        folder = self.root / "translations" / language
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / file
        existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        existing.update(entries)
        l10n.write_json(path, existing)

    def translation(self, language, file="app.json"):
        return json.loads((self.root / "translations" / language / file).read_text(encoding="utf-8"))

    def source(self, file="app.json"):
        return json.loads((self.root / "source" / file).read_text(encoding="utf-8"))


@pytest.fixture
def workspace(tmp_path):
    return Workspace(tmp_path)


def machine(text, source):
    return {"text": text, "source": source, "status": "machine"}
