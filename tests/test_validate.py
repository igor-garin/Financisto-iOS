import json

import pytest

from conftest import machine
from export_xcstrings import export
from validate import check, incomplete


@pytest.fixture
def exported(workspace):
    export(workspace.root, workspace.catalogs)
    return workspace


ITEMS = {"one": "%lld item", "other": "%lld items"}
RU_ITEMS = {"one": "%lld элемент", "few": "%lld элемента", "many": "%lld элементов", "other": "%lld элемента"}


def errors_for(workspace, language, key, entry, file="app.json"):
    workspace.translate(language, {key: entry}, file)
    return check(workspace.root)


def test_no_translations_is_valid(exported):
    assert check(exported.root) == []


def test_missing_entries_are_valid(exported):
    assert errors_for(exported, "ru", "Save", machine("Сохранить", "Save")) == []


def test_good_entries_pass(exported):
    exported.translate(
        "ru",
        {
            "Save": {"text": "Сохранить", "source": "Save", "status": "human"},
            "Filter.status.all": machine("Все", "All"),
            "Delete %@?": machine("Удалить %@?", "Delete %@?"),
            "%@ on %@": machine("%2$@: %1$@", "%1$@ on %2$@"),
            "%lld items": machine(RU_ITEMS, ITEMS),
        },
    )
    exported.translate("ko", {"%lld items": machine({"other": "%lld개"}, ITEMS)})
    exported.translate(
        "ru",
        {"NSCameraUsageDescription": machine("Использует камеру.", "Uses the camera.")},
        "infoplist.json",
    )
    assert check(exported.root) == []


@pytest.mark.parametrize(
    "key, entry, expected",
    [
        ("Removed", machine("Текст", "Removed"), "unknown key"),
        ("Debug only", machine("Текст", "Debug only"), "unknown key"),
        ("Filter.status.all", machine("Все", "Everything"), "stale"),
        ("Save", {"text": "Сохранить", "source": "Save", "status": "guess"}, "status"),
        ("Save", {"text": "Сохранить", "source": "Save"}, "fields"),
        ("Save", {"text": "Сохранить", "source": "Save", "status": "machine", "by": "me"}, "fields"),
        ("Save", machine("", "Save"), "empty"),
        ("Save", machine("   ", "Save"), "empty"),
        ("Save", machine(" Сохранить", "Save"), "whitespace"),
        ("Save", machine(RU_ITEMS, "Save"), "not a plural"),
        ("Delete %@?", machine("Удалить?", "Delete %@?"), "placeholder"),
        ("Delete %@?", machine("Удалить %lld?", "Delete %@?"), "placeholder"),
        ("Delete %@?", machine("Удалить %@ %@?", "Delete %@?"), "placeholder"),
        ("Delete %@?", machine("Удалить 100 %?", "Delete %@?"), "format"),
        ("%@ on %@", machine("%1$@ %1$@", "%1$@ on %2$@"), "placeholder"),
        ("Save", machine("Смотрите https://example.com", "Save"), "link or markup"),
        ("Save", machine("Смотрите www.example.com", "Save"), "link or markup"),
        ("Save", machine("<b>Сохранить</b>", "Save"), "link or markup"),
        ("Save", machine("[Сохранить](x)", "Save"), "link or markup"),
        ("Save", machine("**Сохранить**", "Save"), "link or markup"),
        ("Save", machine("Пишите me@example.com", "Save"), "link or markup"),
        ("Save", machine("Сохр‮анить", "Save"), "invisible"),
        ("Save", machine("Сохр​анить", "Save"), "invisible"),
        ("Save", machine("x" * 61, "Save"), "too long"),
        ("%lld items", machine("%lld элементов", ITEMS), "plural"),
        ("%lld items", machine({"one": "%lld", "other": "%lld"}, ITEMS), "plural"),
        ("%lld items", machine({**RU_ITEMS, "two": "%lld"}, ITEMS), "plural"),
        ("%lld items", machine({**RU_ITEMS, "many": "много"}, ITEMS), "placeholder"),
        ("%lld items", machine({**RU_ITEMS, "one": "1 элемент"}, ITEMS), "placeholder"),
    ],
)
def test_bad_entries_fail(exported, key, entry, expected):
    errors = errors_for(exported, "ru", key, entry)
    assert errors, "expected an error"
    assert expected in errors[0]
    assert "ru/app.json" in errors[0]
    assert key in errors[0]


def test_long_source_allows_a_long_translation(exported, workspace):
    source = workspace.source("infoplist.json")["NSCameraUsageDescription"]["text"]
    assert errors_for(
        exported, "de", "NSCameraUsageDescription", machine("x" * 60, source), "infoplist.json"
    ) == []


def test_unknown_language_fails(exported):
    errors = errors_for(exported, "xx", "Save", machine("x", "Save"))
    assert any("languages.json" in error for error in errors)


def test_english_is_not_a_translation(exported):
    errors = errors_for(exported, "en", "Save", machine("x", "Save"))
    assert any("languages.json" in error for error in errors)


def test_unknown_file_fails(exported):
    errors = errors_for(exported, "ru", "Save", machine("x", "Save"), "other.json")
    assert any("other.json" in error for error in errors)


def test_broken_json_fails(exported):
    folder = exported.root / "translations" / "ru"
    folder.mkdir(parents=True)
    (folder / "app.json").write_text("{", encoding="utf-8")
    assert any("ru/app.json" in error for error in check(exported.root))


def write_glossary(workspace, language, value):
    folder = workspace.root / "glossary"
    folder.mkdir(exist_ok=True)
    (folder / f"{language}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_a_good_glossary_passes(exported):
    write_glossary(exported, "ru", {"style": "Кратко", "terms": {"payee": {"translation": "получатель", "note": "n"}}})
    assert check(exported.root) == []


@pytest.mark.parametrize(
    "language, glossary, expected",
    [
        ("xx", {"style": "s", "terms": {}}, "languages.json"),
        ("ru", {"terms": {}}, "style"),
        ("ru", {"style": "s"}, "terms"),
        ("ru", {"style": "s", "terms": {"payee": {"note": "n"}}}, "payee"),
    ],
)
def test_a_bad_glossary_fails(exported, language, glossary, expected):
    write_glossary(exported, language, glossary)
    errors = check(exported.root)
    assert any("glossary" in error and expected in error for error in errors), errors


def test_a_language_needs_every_field(exported):
    languages = json.loads((exported.root / "languages.json").read_text(encoding="utf-8"))
    languages["ru"]["plurals"] = ["one"]
    del languages["de"]["native"]
    (exported.root / "languages.json").write_text(json.dumps(languages), encoding="utf-8")
    errors = check(exported.root)
    assert any("ru" in error and "other" in error for error in errors)
    assert any("de" in error and "native" in error for error in errors)


def test_category_titles_differ(exported):
    """Pickers and Smart Import show a category's title without its parent."""
    exported.translate(
        "ru",
        {
            "category.gifts.gifts": machine("Подарки", "Gifts"),
            "category.income.gifts": machine("Подарки", "Gifts Received"),
        },
    )
    assert check(exported.root) == [
        "translations/ru/app.json: 'category.income.gifts': same title as 'category.gifts.gifts'"
    ]


def test_distinct_category_titles_pass(exported):
    exported.translate(
        "ru",
        {
            "category.gifts.gifts": machine("Подарки", "Gifts"),
            "category.income.gifts": machine("Полученные подарки", "Gifts Received"),
        },
    )
    assert check(exported.root) == []


# --- the release gate: every language has every string -------------------------------------


def _fill_every_language(workspace):
    languages = json.loads((workspace.root / "languages.json").read_text(encoding="utf-8"))
    for file in ("app.json", "infoplist.json"):
        source = workspace.source(file)
        for language, info in languages.items():
            entries = {}
            for key, entry in source.items():
                text = entry["text"]
                if isinstance(text, dict):
                    text = {category: text["other"] for category in info["plurals"]}
                entries[key] = {"text": text, "source": entry["text"], "status": "machine"}
            workspace.translate(language, entries, file)


def test_a_complete_repo_passes_the_release_check(exported):
    _fill_every_language(exported)

    assert check(exported.root) == []
    assert incomplete(exported.root) == []


def test_a_missing_string_fails_the_release_check_but_not_the_ordinary_one(exported):
    _fill_every_language(exported)
    entries = exported.translation("de")
    del entries["Save"]
    (exported.root / "translations" / "de" / "app.json").write_text(json.dumps(entries), encoding="utf-8")

    assert check(exported.root) == []
    assert incomplete(exported.root) == ["translations/de/app.json: 1 string missing: 'Save'"]


def test_a_language_with_no_translations_fails_the_release_check(exported):
    _fill_every_language(exported)
    import shutil

    shutil.rmtree(exported.root / "translations" / "ko")

    problems = incomplete(exported.root)
    assert len(problems) == 2 and all(p.startswith("translations/ko/") for p in problems)
