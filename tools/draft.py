#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["anthropic>=1"]
# ///
"""Maintainer tool: fills missing and out-of-date translations with machine drafts, using the Claude
Batches API. It never replaces text a person wrote, and writes only drafts that pass validation.

    uv run tools/draft.py ru de [--limit N] [--dry-run] [--batch <id>]
    uv run tools/draft.py --all

--limit drafts a sample of N strings per language. --dry-run prints the size and rough cost, and needs
no API key. --batch picks up a batch whose run was interrupted, without paying for it twice.
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

from l10n import FILES, MODEL, ROOT, message_json, read_json, write_json
from validate import check_entry

CHUNK_SIZE = 40
MAX_ROUNDS = 3
MAX_TOKENS = 16000
EFFORT = "high"

# Batches API rates for this model, per million tokens.
INPUT_DOLLARS = 2.0
OUTPUT_DOLLARS = 10.0

_INSTRUCTIONS = """\
You translate the interface of Financisto, a personal finance app for iPhone, from English into {language}.
Write your own translations. Don't reproduce the wording of other apps.

The user message is a JSON list of strings. Each has an `id`, and either `text` or, for a count, `forms`,
the English plural forms. `comment` and `screens` say what it means and where it appears, when known.
Return every id exactly once: `strings` for those with `text`, `plurals` for those with `forms`.

Rules:
- Write what a native speaker expects to read in a well-made iPhone app, using Apple's usual terms for
  your language. Keep labels and buttons short, since they have little room.
- Money is at stake, so be exact. Keep the meaning of actions such as Delete, Clear and Reconcile.
- Keep every placeholder listed in `placeholders`, spelled the same. You may move them. `%@` is text and
  `%lld` is a number. Write a percent sign as `%%`. Never add a placeholder.
- In `plurals`, write the form each category needs. Every form keeps every placeholder, including `one`,
  which in some languages also covers numbers such as 21. Never write the number 1 as a digit or a word in
  place of the placeholder, even where the English does.
- A title such as "%@ on %@" fills in values you can't see, so keep the sentence neutral when the grammar
  depends on them.
- Add no links, email addresses, Markdown or HTML. Keep "Financisto" as it is.
- Use the glossary below for its terms, inflected as the sentence needs.

Style for {language}: {style}

Glossary (JSON):
{terms}
"""


@dataclass
class Report:
    written: int = 0
    rejected: list[tuple[str, str, str, str]] = field(default_factory=list)
    stale_human: list[tuple[str, str, str]] = field(default_factory=list)
    unanswered: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class _Chunk:
    language: str
    file: str
    keys: dict[int, str]
    request: dict


def _system_prompt(root: Path, language: str, languages: dict) -> str:
    path = root / "glossary" / f"{language}.json"
    glossary = read_json(path) if path.exists() else {}
    return _INSTRUCTIONS.format(
        language=languages[language]["english"],
        style=glossary.get("style", "Natural and concise."),
        terms=json.dumps(glossary.get("terms", {}), ensure_ascii=False, indent=1, sort_keys=True),
    )


def _schema(plurals: list[str]) -> dict:
    def array_of(properties: dict) -> dict:
        return {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "integer"}, **properties},
                "required": ["id", *properties],
                "additionalProperties": False,
            },
        }

    return {
        "type": "object",
        "properties": {
            "strings": array_of({"text": {"type": "string"}}),
            "plurals": array_of({category: {"type": "string"} for category in plurals}),
        },
        "required": ["strings", "plurals"],
        "additionalProperties": False,
    }


def _item(number: int, source: dict) -> dict:
    item: dict = {"id": number}
    item["forms" if isinstance(source["text"], dict) else "text"] = source["text"]
    for field_name in ("comment", "screens", "placeholders"):
        if field_name in source:
            item[field_name] = source[field_name]
    return item


def _pending(root: Path, language: str, file: str) -> tuple[list[str], list[str]]:
    """The keys to draft, and the keys whose English changed under a person's translation."""
    path = root / "source" / file
    source = read_json(path) if path.exists() else {}
    existing_path = root / "translations" / language / file
    existing = read_json(existing_path) if existing_path.exists() else {}
    to_draft, stale_human = [], []
    for key in sorted(source):
        entry = existing.get(key)
        if entry is None:
            to_draft.append(key)
        elif entry["source"] != source[key]["text"]:
            (stale_human if entry["status"] == "human" else to_draft).append(key)
    return to_draft, stale_human


def _plan(root: Path, languages: list[str], limit: int | None) -> list[_Chunk]:
    known = read_json(root / "languages.json")
    chunks = []
    for language in languages:
        system = _system_prompt(root, language, known)
        output_config = {
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": _schema(known[language]["plurals"])},
        }
        remaining = limit
        for file in FILES:
            keys, _ = _pending(root, language, file)
            if remaining is not None:
                keys, remaining = keys[:remaining], remaining - len(keys[:remaining])
            if not keys:
                continue
            source = read_json(root / "source" / file)
            for start in range(0, len(keys), CHUNK_SIZE):
                part = dict(enumerate(keys[start : start + CHUNK_SIZE]))
                items = [_item(number, source[key]) for number, key in part.items()]
                request = {
                    # The API allows only letters, digits, - and _ here.
                    "custom_id": f"{language}__{Path(file).stem}__{start}",
                    "params": {
                        "model": MODEL,
                        "max_tokens": MAX_TOKENS,
                        "output_config": output_config,
                        "system": system,
                        "messages": [{"role": "user", "content": json.dumps(items, ensure_ascii=False)}],
                    },
                }
                chunks.append(_Chunk(language, file, part, request))
    return chunks


def build_requests(root: Path, languages: list[str], limit: int | None) -> list[dict]:
    return [chunk.request for chunk in _plan(root, languages, limit)]


def estimate(requests: list[dict]) -> SimpleNamespace:
    """A rough cost: about 3 characters to a token, with output and thinking twice the text sent."""
    system = sum(len(request["params"]["system"]) for request in requests) // 3
    text = sum(len(request["params"]["messages"][0]["content"]) for request in requests) // 3
    output = text * 2
    dollars = ((system + text) * INPUT_DOLLARS + output * OUTPUT_DOLLARS) / 1_000_000
    return SimpleNamespace(requests=len(requests), input_tokens=system + text, output_tokens=output, dollars=dollars)


def draft(
    client,
    root: Path,
    languages: list[str],
    limit: int | None = None,
    poll_seconds: int = 60,
    batch_id: str | None = None,
) -> Report:
    report = Report()
    known = read_json(root / "languages.json")
    rejected: dict[tuple[str, str, str], str] = {}

    planned = sum(len(chunk.keys) for chunk in _plan(root, languages, limit))

    # A sample gets one round: another would plan the next strings, not retry these.
    for _ in range(1 if limit is not None else MAX_ROUNDS):
        chunks = _plan(root, languages, limit)
        if not chunks:
            break
        answers = _run_batch(client, [chunk.request for chunk in chunks], poll_seconds, batch_id, report)
        batch_id = None
        for chunk in chunks:
            if (payload := answers.get(chunk.request["custom_id"])) is not None:
                report.written += _apply(root, chunk, payload, known[chunk.language]["plurals"], rejected)

    report.rejected = sorted((*where, problem) for where, problem in rejected.items())
    report.unanswered = planned - report.written - len(rejected)
    for language in languages:
        for file in FILES:
            report.stale_human += [(language, file, key) for key in _pending(root, language, file)[1]]
    return report


def _run_batch(client, requests, poll_seconds, batch_id, report: Report) -> dict[str, dict]:
    batches = client.messages.batches
    if batch_id is None:
        batch_id = batches.create(requests=requests).id
    print(f"Batch {batch_id}: {len(requests)} requests. To resume this one, pass --batch {batch_id}", flush=True)

    while batches.retrieve(batch_id).processing_status != "ended":
        time.sleep(poll_seconds)

    # Results arrive in any order, so they're matched by id.
    answers = {}
    for result in batches.results(batch_id):
        if result.result.type != "succeeded":
            continue
        message = result.result.message
        report.input_tokens += message.usage.input_tokens
        report.output_tokens += message.usage.output_tokens
        if (payload := message_json(message)) is not None:
            answers[result.custom_id] = payload
    return answers


def _apply(root: Path, chunk: _Chunk, payload: dict, plurals: list[str], rejected: dict) -> int:
    source = read_json(root / "source" / chunk.file)
    path = root / "translations" / chunk.language / chunk.file
    entries = read_json(path) if path.exists() else {}
    written = 0

    answered = [(item["id"], item["text"]) for item in payload.get("strings", [])]
    answered += [
        (item["id"], {category: item[category] for category in plurals if category in item})
        for item in payload.get("plurals", [])
    ]
    for number, text in answered:
        key = chunk.keys.get(number)
        if key is None:
            continue
        english = source[key]["text"]
        entry = {"text": text, "source": english, "status": "machine"}
        where = (chunk.language, chunk.file, key)
        if problem := check_entry(entry, english, set(plurals)):
            rejected[where] = problem
            continue
        rejected.pop(where, None)
        entries[key] = entry
        written += 1

    if written:
        write_json(path, entries)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("languages", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--batch")
    args = parser.parse_args()

    known = read_json(ROOT / "languages.json")
    languages = sorted(known) if args.all else args.languages
    unknown = [language for language in languages if language not in known]
    if unknown or not languages:
        parser.error(f"name languages from languages.json, or pass --all (unknown: {unknown})")

    requests = build_requests(ROOT, languages, args.limit)
    guess = estimate(requests)
    print(
        f"{guess.requests} requests, roughly {guess.input_tokens:,} input and {guess.output_tokens:,} output "
        f"tokens, about ${guess.dollars:.2f}"
    )
    if args.dry_run or not requests:
        return 0

    import anthropic

    try:
        report = draft(anthropic.Anthropic(), ROOT, languages, args.limit, batch_id=args.batch)
    except anthropic.APIError as error:
        print(f"The API call failed: {error}", file=sys.stderr)
        return 2

    dollars = (report.input_tokens * INPUT_DOLLARS + report.output_tokens * OUTPUT_DOLLARS) / 1_000_000
    print(f"Wrote {report.written} drafts, using {report.input_tokens:,} + {report.output_tokens:,} tokens, ${dollars:.2f}")
    for language, file, key, problem in report.rejected:
        print(f"Rejected: {language}/{file}: {key!r}: {problem}", file=sys.stderr)
    for language, file, key in report.stale_human:
        print(f"The English changed under a person's translation: {language}/{file}: {key!r}", file=sys.stderr)
    if report.unanswered:
        print(f"{report.unanswered} strings got no answer. Run this again to retry them.", file=sys.stderr)
    return 1 if report.rejected or report.unanswered else 0


if __name__ == "__main__":
    sys.exit(main())
