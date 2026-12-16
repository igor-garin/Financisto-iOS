import json

import pytest

from conftest import machine
from draft import MAX_ROUNDS, build_requests, draft, estimate
from export_xcstrings import export
from fake_claude import FakeClient, failed, succeeded
from validate import check

ITEMS = {"one": "%lld item", "other": "%lld items"}
RU_ITEMS = {"one": "%lld элемент", "few": "%lld элемента", "many": "%lld элементов", "other": "%lld элемента"}


@pytest.fixture
def exported(workspace):
    export(workspace.root, workspace.catalogs)
    return workspace


def items_in(request):
    return json.loads(request["params"]["messages"][0]["content"])


def good_answer(request):
    """Translates every item well: English text in capitals, keeping placeholders."""
    sent = items_in(request)
    plurals_needed = request["params"]["output_config"]["format"]["schema"]["properties"]["plurals"]["items"]["required"]
    return succeeded(
        request["custom_id"],
        {
            "strings": [{"id": item["id"], "text": f"Т {item['text']}"} for item in sent if "text" in item],
            "plurals": [
                {"id": item["id"], **{name: f"Т {item['forms']['other']}" for name in plurals_needed if name != "id"}}
                for item in sent
                if "forms" in item
            ],
        },
    )


def run(workspace, answer=good_answer, languages=("ru",), **options):
    client = FakeClient(answer)
    report = draft(client, workspace.root, list(languages), poll_seconds=0, **options)
    return client, report


def test_fills_every_missing_entry_as_machine(exported):
    _, report = run(exported)
    translated = exported.translation("ru")
    assert set(translated) == set(exported.source())
    assert translated["Save"] == machine("Т Save", "Save")
    assert translated["Filter.status.all"] == machine("Т All", "All")
    assert translated["%lld items"]["source"] == ITEMS
    assert set(translated["%lld items"]["text"]) == {"one", "few", "many", "other"}
    assert exported.translation("ru", "infoplist.json")["NSCameraUsageDescription"]["status"] == "machine"
    assert check(exported.root) == []
    assert report.written == len(exported.source()) + 1
    assert report.rejected == []


def test_a_language_with_one_plural_form_gets_one(exported):
    run(exported, languages=("ko",))
    assert set(exported.translation("ko")["%lld items"]["text"]) == {"other"}


def test_never_touches_human_text_or_good_machine_text(exported):
    human = {"text": "Записать", "source": "Save", "status": "human"}
    kept = machine("Все", "All")
    exported.translate("ru", {"Save": human, "Filter.status.all": kept})
    client, _ = run(exported)
    sent = [item["text"] for request in client.batches.created[0] for item in items_in(request) if "text" in item]
    assert "Save" not in sent
    assert "All" not in sent
    assert exported.translation("ru")["Save"] == human
    assert exported.translation("ru")["Filter.status.all"] == kept


def test_redrafts_stale_machine_text_but_reports_stale_human_text(exported):
    stale_human = {"text": "Все", "source": "Everything", "status": "human"}
    exported.translate("ru", {"Filter.status.all": stale_human})
    exported.translate("de", {"Filter.status.all": machine("Alle", "Everything")})
    _, report = run(exported, languages=("ru", "de"))
    assert exported.translation("ru")["Filter.status.all"] == stale_human
    assert report.stale_human == [("ru", "app.json", "Filter.status.all")]
    assert exported.translation("de")["Filter.status.all"] == machine("Т All", "All")


def test_nothing_to_do_sends_nothing(exported):
    run(exported)
    client, report = run(exported)
    assert client.batches.created == []
    assert report.written == 0


def test_a_bad_translation_is_retried_and_never_written(exported):
    def drops_placeholder(request):
        answer = good_answer(request)
        payload = json.loads(answer.result.message.content[1].text)
        for entry in payload["strings"]:
            entry["text"] = entry["text"].replace("%@", "").replace("%1$@", "").replace("%2$@", "")
        return succeeded(request["custom_id"], payload)

    client, report = run(exported, drops_placeholder)
    assert len(client.batches.created) == MAX_ROUNDS
    translated = exported.translation("ru")
    assert "Delete %@?" not in translated
    assert "Save" in translated
    assert any(key == "Delete %@?" for _, _, key, _ in report.rejected)
    assert check(exported.root) == []


def test_a_retry_can_succeed(exported):
    rounds = []

    def wrong_first(request):
        if not rounds:
            rounds.append(1)
            return failed(request["custom_id"], "expired")
        return good_answer(request)

    client, report = run(exported, wrong_first)
    assert len(client.batches.created) == 2
    assert set(exported.translation("ru")) == set(exported.source())
    assert report.rejected == []


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_an_unfinished_answer_is_not_used(exported, stop_reason):
    def cut_off(request):
        answer = good_answer(request)
        return succeeded(request["custom_id"], json.loads(answer.result.message.content[1].text), stop_reason)

    _, report = run(exported, cut_off)
    assert not (exported.root / "translations" / "ru" / "app.json").exists()
    assert report.written == 0
    assert report.unanswered > 0


def test_ids_the_model_invented_are_ignored(exported):
    def invents(request):
        answer = good_answer(request)
        payload = json.loads(answer.result.message.content[1].text)
        payload["strings"].append({"id": 9999, "text": "Лишнее"})
        return succeeded(request["custom_id"], payload)

    run(exported, invents)
    assert "Лишнее" not in json.dumps(exported.translation("ru"), ensure_ascii=False)


def test_resumes_an_existing_batch_without_creating_one(exported):
    client = FakeClient(good_answer)
    requests = build_requests(exported.root, ["ru"], limit=None)
    client.batches.created.append(requests)
    draft(client, exported.root, ["ru"], poll_seconds=0, batch_id="batch-1")
    assert len(client.batches.created) == 1
    assert "batch-1" in client.batches.retrieved
    assert "Save" in exported.translation("ru")


def test_requests_carry_context_and_a_strict_schema(exported):
    (exported.root / "glossary").mkdir()
    (exported.root / "glossary" / "ru.json").write_text(
        json.dumps({"style": "Кратко", "terms": {"payee": {"translation": "получатель", "note": "n"}}}),
        encoding="utf-8",
    )
    requests = build_requests(exported.root, ["ru"], limit=None)
    params = requests[0]["params"]
    assert params["model"] == "claude-opus-5-5"
    assert "fallbacks" not in params
    assert "получатель" in params["system"]
    assert "Кратко" in params["system"]
    assert "Russian" in params["system"]

    everything = [item for request in requests for item in items_in(request)]
    delete = next(item for item in everything if item.get("text") == "Delete %@?")
    assert delete["comment"] == "A confirmation; the argument is a title."
    assert delete["placeholders"] == ["%@"]

    plural = next(item for item in everything if item.get("forms") == ITEMS)
    assert plural["forms"] == ITEMS

    schema = params["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False
    forms = schema["properties"]["plurals"]["items"]
    assert set(forms["required"]) == {"id", "one", "few", "many", "other"}
    assert forms["additionalProperties"] is False


def test_limit_takes_a_sample_per_language(exported):
    requests = build_requests(exported.root, ["ru", "de"], limit=2)
    by_language = {}
    for request in requests:
        language = request["custom_id"].split("__")[0]
        by_language[language] = by_language.get(language, 0) + len(items_in(request))
    assert by_language == {"ru": 2, "de": 2}


def test_a_finished_sample_has_nothing_unanswered(exported):
    client, report = run(exported, limit=2)
    assert len(client.batches.created) == 1
    assert report.written == 2
    assert report.unanswered == 0


def test_estimate_counts_requests_without_a_client(exported):
    result = estimate(build_requests(exported.root, ["ru"], limit=None))
    assert result.requests >= 1
    assert result.dollars > 0
