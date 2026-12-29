---
description: "Texts in three languages, dates, plurals, links and calendar files"
trigger: glob
globs: "src/aktivup/locales/*.json, src/aktivup/i18n.py, src/aktivup/links.py"
---
# Texts

- Languages: `hy` (main, shown first), `ru`, `en`. The three files have the same keys, a test checks it.
- Write each language naturally, do not translate word by word. Armenian uses Armenian punctuation.
- Never build a sentence from pieces in code. Use a whole text with `{name}` placeholders.
- Plural forms: Russian has three, English two, Armenian one. Use `i18n.plural`.
- Trip names: Armenian is required, empty `ru` or `en` fall back through `i18n.tr`.
- Dates, money and phones are formatted only in `i18n.py`.
- Armenian words are long. Look at buttons and menus in `hy` at 360 px.
- `.ics`: lines end with CRLF and are folded at 75 bytes, not characters. The end date of an all-day event is the next day.
- Links in texts of people go through `links.linked`: Jinja's `urlize` takes `։`, `՝` and `«»` as a part of the address.
- WhatsApp: `wa.me/<digits>?text=...`. The text is in the language of the visitor.
