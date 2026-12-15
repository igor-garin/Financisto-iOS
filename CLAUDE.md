# Financisto translations — CLAUDE.md

The translations of the Financisto iOS app, published under MIT so anyone can correct them. The app's
own code isn't here.

```bash
uv run pytest               # tools' tests
uv run tools/validate.py    # the repo's own check, as in CI
uv run tools/validate.py --complete   # the app's release gate: every language has every string
```

## How it fits together

- `source/` is generated from the app's String Catalogs; never edit it by hand. `export_xcstrings.py`
  also removes translations of strings the app dropped.
- `translations/<language>/` is what people and drafts write. An entry records its `source` English, so a
  changed string shows up as stale, and its `status`, `machine` or `human`.
- `import_xcstrings.py` refuses to run unless `validate.py` passes and `source/` matches the catalogs. It
  replaces every non-English translation in the catalogs, and `status` stays out of them.
- `draft.py` fills missing and stale entries through the Batches API, never replaces `human` text, and writes only
  what passes `validate.py`. Requests are matched to results by `custom_id`, because results arrive in any order.
  Server-side refusal fallbacks aren't allowed on batches, so a refused chunk simply gets drafted on the next run.
- `review_pr.py` back-translates and flags changes in meaning, which no deterministic check can catch. It treats
  translations as untrusted text.
- `glossary/<language>.json` holds a language's style and its finance terms, and `draft.py` puts them in the prompt.
- `languages.json` lists each language's CLDR plural categories; `tests/test_repo.py` compares them with
  Babel. iOS picks a form by the same rules.

## Rules

- This repo is public. Nothing from the app's private data goes in: no personal data, server addresses, or
  test accounts. Screenshots show only made-up data.
- No text from GPL apps, including the Android apps Financisto is related to: everything here must be
  licensable under MIT.
- The checks and catalog tools use only the standard library, so contributors can run them without installing
  anything else. Test dependencies are in the `dev` group. `draft.py` and `review_pr.py` declare the Anthropic
  SDK in their own script headers, and import it only when they make a real call, so their tests need neither
  the SDK nor a key.
- CI runs on pull requests from forks with read-only access and no secrets. Keep tools that need an API key
  out of it.
