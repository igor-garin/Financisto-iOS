"""Checks this repo's own files, as CI does."""

import json
from pathlib import Path

import pytest
from babel import Locale

import l10n
from validate import check

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = json.loads((ROOT / "languages.json").read_text(encoding="utf-8"))


def test_the_repo_is_valid():
    assert check(ROOT) == []


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_plural_categories_match_cldr(code):
    tags = Locale.parse(code.replace("-", "_")).plural_form.tags | {"other"}
    assert set(LANGUAGES[code]["plurals"]) == tags


def test_files_use_the_shared_layout(tmp_path):
    path = tmp_path / "x.json"
    l10n.write_json(path, {"b": "é", "a": 1})
    assert path.read_text(encoding="utf-8") == '{\n  "a": 1,\n  "b": "é"\n}\n'
