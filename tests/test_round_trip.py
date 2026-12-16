import json
import shutil
import subprocess

import pytest

from conftest import machine
from export_xcstrings import export, is_current
from import_xcstrings import ImportRefused, import_translations
from validate import check

ITEMS = {"one": "%lld item", "other": "%lld items"}
TIMES = {"one": "%1$@ for %2$lld time", "other": "%1$@ for %2$lld times"}
RU_ITEMS = {"one": "%lld элемент", "few": "%lld элемента", "many": "%lld элементов", "other": "%lld элемента"}


def test_export_writes_what_translators_need(workspace):
    export(workspace.root, workspace.catalogs)
    source = workspace.source()
    assert source["Save"] == {"text": "Save"}
    assert source["Delete %@?"] == {
        "text": "Delete %@?",
        "comment": "A confirmation; the argument is a title.",
        "placeholders": ["%@"],
    }
    assert source["Filter.status.all"]["text"] == "All"
    assert source["%@ on %@"]["placeholders"] == ["%1$@", "%2$@"]
    assert source["%lld items"]["text"] == ITEMS
    assert source["%@ for %lld times"]["text"] == TIMES
    assert source["%@ for %lld times"]["placeholders"] == ["%1$@", "%2$lld"]
    assert workspace.source("infoplist.json")["NSCameraUsageDescription"]["text"] == "Uses the camera."


def test_export_skips_what_is_not_for_translation(workspace):
    export(workspace.root, workspace.catalogs)
    source = workspace.source()
    for key in ["", "%@ -> %@", "Debug only"]:
        assert key not in source


def test_export_adds_screens(workspace, tmp_path):
    screens = tmp_path / "screens.json"
    screens.write_text(json.dumps({"Save": ["Blotter", "AccountEdit"], "Gone": ["Reports"]}), encoding="utf-8")
    export(workspace.root, workspace.catalogs, screens)
    source = workspace.source()
    assert source["Save"]["screens"] == ["AccountEdit", "Blotter"]
    assert "Gone" not in source


def test_export_drops_translations_of_removed_strings(workspace):
    export(workspace.root, workspace.catalogs)
    workspace.translate("ru", {"Save": machine("Сохранить", "Save"), "Removed": machine("Убрано", "Removed")})
    export(workspace.root, workspace.catalogs)
    assert set(workspace.translation("ru")) == {"Save"}
    assert check(workspace.root) == []


def test_is_current_notices_a_changed_catalog(workspace):
    export(workspace.root, workspace.catalogs)
    assert is_current(workspace.root, workspace.catalogs)
    catalog = workspace.catalog()
    catalog["strings"]["New string"] = {}
    (workspace.catalogs / "Localizable.xcstrings").write_text(json.dumps(catalog), encoding="utf-8")
    assert not is_current(workspace.root, workspace.catalogs)


def test_round_trip_without_translations_changes_nothing(workspace):
    before = workspace.catalog_bytes()
    export(workspace.root, workspace.catalogs)
    import_translations(workspace.root, workspace.catalogs)
    assert workspace.catalog_bytes() == before


def test_import_writes_every_form(workspace):
    export(workspace.root, workspace.catalogs)
    workspace.translate(
        "ru",
        {
            "Save": machine("Сохранить", "Save"),
            "%lld items": machine(RU_ITEMS, ITEMS),
        },
    )
    workspace.translate(
        "ru",
        {"NSCameraUsageDescription": machine("Использует камеру.", "Uses the camera.")},
        "infoplist.json",
    )
    import_translations(workspace.root, workspace.catalogs)

    strings = workspace.catalog()["strings"]
    assert strings["Save"]["localizations"]["ru"] == {"stringUnit": {"state": "translated", "value": "Сохранить"}}
    plural = strings["%lld items"]["localizations"]["ru"]["variations"]["plural"]
    assert {category: unit["stringUnit"]["value"] for category, unit in plural.items()} == RU_ITEMS
    assert all(unit["stringUnit"]["state"] == "translated" for unit in plural.values())
    assert strings["%lld items"]["localizations"]["en"]["variations"]["plural"]["one"]["stringUnit"]["value"] == "%lld item"
    camera = workspace.catalog("InfoPlist.xcstrings")["strings"]["NSCameraUsageDescription"]
    assert camera["localizations"]["ru"]["stringUnit"]["value"] == "Использует камеру."
    assert camera["extractionState"] == "manual"


def test_import_twice_gives_the_same_catalog(workspace):
    export(workspace.root, workspace.catalogs)
    workspace.translate("ru", {"Save": machine("Сохранить", "Save")})
    import_translations(workspace.root, workspace.catalogs)
    first = workspace.catalog_bytes()
    import_translations(workspace.root, workspace.catalogs)
    assert workspace.catalog_bytes() == first


def test_export_after_import_leaves_source_unchanged(workspace):
    export(workspace.root, workspace.catalogs)
    before = workspace.source()
    workspace.translate("ru", {"Save": machine("Сохранить", "Save")})
    import_translations(workspace.root, workspace.catalogs)
    export(workspace.root, workspace.catalogs)
    assert workspace.source() == before


def test_import_removes_a_translation_the_repo_no_longer_has(workspace):
    before = workspace.catalog_bytes()
    export(workspace.root, workspace.catalogs)
    workspace.translate("ru", {"Save": machine("Сохранить", "Save")})
    import_translations(workspace.root, workspace.catalogs)
    shutil.rmtree(workspace.root / "translations" / "ru")
    import_translations(workspace.root, workspace.catalogs)
    assert workspace.catalog_bytes() == before


def test_import_keeps_the_status_out_of_the_catalog(workspace):
    export(workspace.root, workspace.catalogs)
    workspace.translate("ru", {"Save": machine("Сохранить", "Save")})
    import_translations(workspace.root, workspace.catalogs)
    assert "machine" not in (workspace.catalogs / "Localizable.xcstrings").read_text(encoding="utf-8")


def test_import_refuses_invalid_translations(workspace):
    export(workspace.root, workspace.catalogs)
    before = workspace.catalog_bytes()
    workspace.translate("ru", {"Delete %@?": machine("Удалить?", "Delete %@?")})
    with pytest.raises(ImportRefused, match="placeholder"):
        import_translations(workspace.root, workspace.catalogs)
    assert workspace.catalog_bytes() == before


def test_import_refuses_when_english_has_moved_on(workspace):
    export(workspace.root, workspace.catalogs)
    catalog = workspace.catalog()
    catalog["strings"]["New string"] = {}
    (workspace.catalogs / "Localizable.xcstrings").write_text(json.dumps(catalog), encoding="utf-8")
    with pytest.raises(ImportRefused, match="export"):
        import_translations(workspace.root, workspace.catalogs)


def test_import_records_the_version(workspace, tmp_path):
    export(workspace.root, workspace.catalogs)
    version = tmp_path / "VERSION"
    import_translations(workspace.root, workspace.catalogs, version)
    assert version.read_text(encoding="utf-8").strip() == "uncommitted"

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
            cwd=workspace.root,
            check=True,
            capture_output=True,
        )

    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "x")
    head = subprocess.run(
        ["git", "rev-parse", "--short=12", "HEAD"], cwd=workspace.root, check=True, capture_output=True, text=True
    ).stdout.strip()
    import_translations(workspace.root, workspace.catalogs, version)
    assert version.read_text(encoding="utf-8").strip() == head

    workspace.translate("ru", {"Save": machine("Сохранить", "Save")})
    import_translations(workspace.root, workspace.catalogs, version)
    assert version.read_text(encoding="utf-8").strip() == f"{head}-dirty"


@pytest.mark.skipif(shutil.which("xcrun") is None, reason="needs Xcode")
def test_imported_catalog_compiles_with_correct_plurals(workspace, tmp_path):
    export(workspace.root, workspace.catalogs)
    workspace.translate(
        "ru",
        {
            "Save": machine("Сохранить", "Save"),
            "%lld items": machine(RU_ITEMS, ITEMS),
        },
    )
    import_translations(workspace.root, workspace.catalogs)
    output = tmp_path / "compiled"
    output.mkdir()
    subprocess.run(
        ["xcrun", "xcstringstool", "compile", str(workspace.catalogs / "Localizable.xcstrings"), "--output-directory", str(output)],
        check=True,
        capture_output=True,
    )
    assert (output / "ru.lproj" / "Localizable.strings").exists()
    plurals = subprocess.run(
        ["plutil", "-convert", "json", "-o", "-", str(output / "ru.lproj" / "Localizable.stringsdict")],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    rule = json.loads(plurals)["%lld items"]
    forms = next(value for value in rule.values() if isinstance(value, dict))
    assert {category: forms[category] for category in RU_ITEMS} == RU_ITEMS
