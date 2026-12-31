---
description: "Texts in three languages, dates, plurals, links and calendar files"
trigger: glob
globs: "src/aktivup/locales/*.json, src/aktivup/i18n.py, src/aktivup/links.py"
---
# Texts

- Languages: `hy` (main, shown first), `ru`, `en`. The three files have the same keys, a test checks it.
- `changes.json` is the window "What is new on the site", newest first. One entry is a version with its day from `CHANGELOG.md` and the lists `added`, `changed`, `fixed`, each line in three languages, at most 200 letters. A new version on top opens the window once for everyone who was here before.
- Write there for a hiker, not for a developer: what they can now do or see, one or two short sentences, nothing about code, Admin or security holes. At most five entries: delete the oldest, history is in `CHANGELOG.md`. Everything is in the HTML of every page, so keep it short.
- Write each language naturally, do not translate word by word. Armenian uses Armenian punctuation.
- Never build a sentence from pieces in code. Use a whole text with `{name}` placeholders.
- Plural forms: Russian has three, English two, Armenian one. Use `i18n.plural`.
- Trip names: Armenian is required, empty `ru` or `en` fall back through `i18n.tr`.
- Dates, money and phones are formatted only in `i18n.py`.
- Armenian words are long. Look at buttons and menus in `hy` at 360 px.
- `.ics`: lines end with CRLF and are folded at 75 bytes, not characters. The end date of an all-day event is the next day.
- Links in texts of people go through `links.linked`: Jinja's `urlize` takes `։`, `՝` and `«»` as a part of the address.
- WhatsApp: `wa.me/<digits>?text=...`. The text is in the language of the visitor.
