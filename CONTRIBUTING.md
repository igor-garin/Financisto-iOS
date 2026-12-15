# Contributing

Thank you for helping. You don't need to be a programmer: most fixes change one line of a JSON file,
and you can do that in the GitHub web editor.

## Fix a translation

1. Open `translations/<language>/app.json` and find the entry.
2. Change `text`.
3. Set `status` to `human`, so the entry won't be replaced by a machine draft.
4. Open a pull request. Say briefly what was wrong.

An entry looks like this:

```json
"Filter.status.all": {
  "text": "Все",
  "source": "All",
  "status": "human"
}
```

`source` is the English it was translated from, so leave it as it is. To see what a string means, look
it up in `source/app.json`: `comment` is a note for translators, and `screens` says where in the app it
appears.

If a word is wrong throughout, also fix it in `glossary/<language>.json`, so that future drafts use the right term.

## Rules the checks enforce

- **Placeholders stay.** `%@` is text and `%lld` is a number, filled in by the app. You can move them,
  but keep each one. When a string has several, they're numbered (`%1$@`, `%2$lld`), and you can reorder
  them freely.
- **A percent sign is written `%%`.**
- **Plurals need every form your language has,** as listed in `languages.json`. Every form keeps the
  number, even `one`, because in some languages `one` also covers numbers such as 21.
- **No links, email addresses or markup** that the English doesn't have.
- **No invisible characters.**
- **Default category titles differ.** Keys starting with `category.` are the categories a new user starts
  with, and the app shows each title without its group, so no two may read the same in one language.
- **Don't edit `source/`.** It's generated from the app. If the English is wrong, open an issue.

Check your change with `uv run tools/validate.py`. The same check runs on every pull request.

The checks can't tell whether a translation is right, so a person reads every change before it's merged.
Please take particular care with buttons: swapping "Delete" and "Keep" would pass every check.

## Add a language

1. Add it to `languages.json` with its [Apple language code](https://developer.apple.com/documentation/xcode/choosing-localization-regions-and-scripts),
   its names, and the plural forms from the [CLDR plural rules](https://www.unicode.org/cldr/charts/latest/supplemental/language_plural_rules.html).
2. Create `translations/<code>/app.json` and `infoplist.json`, using the entry format above.
3. Open a pull request. It can be partial, because the app shows English for anything still missing.

## Licensing

By contributing, you agree that your work is released under the [MIT licence](LICENSE).

Write translations yourself, or use tools whose output you may license this way. Don't copy text from other
apps, whether they're open source or not: their licences may not allow it.
