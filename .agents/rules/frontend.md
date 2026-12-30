---
description: "Design system, templates, JavaScript and browser pitfalls"
trigger: glob
globs: "src/aktivup/templates/**, src/aktivup/static/**"
---
# Frontend

**Design**

- Logo colours only: black, lime `#cbf222`, white, and their shades. Use the variables in `:root` of `site.css`, no new colours. The one exception is `#ffb4a0` for errors.
- Lime is a background with black text, or an accent on black. Never white text on lime.
- Headings: weight 800, `font-stretch: 72%`. Text: Noto Sans.
- Fonts are files in `static/fonts/`, one per alphabet, stored by browsers for a year: a changed font needs a new file name, in `site.css` and in the preload list of `base.html`.
- Buttons are `.btn` with `.outline`, `.black`, `.black-outline`, `.small`. Touch targets are at least 46 px high.
- Breakpoints: 1220, 1020, 940 and 600 px. Check every change at 360 px wide.
- Show keyboard focus, label every field, tie an error to its field and give the wrong field `autofocus`. After a change walk the booking path with Tab, also at 360 px: focus must never hide under the header or the bar with chats.
- A link in a chat shows `about` and `shared` of the page, see `base.html`. Chats show no SVG and maybe no picture over 300 KB: `links.preview` and `images.SIZES`.

- A photo is `<img {{ file|photo('sizes') }} alt="">`. `sizes` is the width the picture takes, with `object-fit: cover` the width of the whole picture, not of the frame. The phone chooses between 960 and 1600 px by it and never takes a file narrower than `sizes` × density: `74vw` on phones gives the small copy up to 430 px at 3x, `100vw` never does. Measure `img.currentSrc` after a change.

**Templates and JavaScript**

- The page works without JavaScript. `site.js` only adds comfort. `[data-nojs]` and `[data-js]` show the right version.
- No inline scripts and no `onclick`. Behaviour is attached through `data-*` attributes.
- No `style=` in tags, the browser blocks it (`CSP`). Values from the database go to `<style nonce="{{ nonce() }}">` in the `head` block, see `hikes.html`.
- One stylesheet, one script, no build step, no framework.
- The site starts empty: every list needs a text for "nothing yet". `test_empty.py` opens such pages.
- The picture of peaks is an `<svg>` drawn by `peaks.py` from the trips with the mark `peak`, a height and a date. After a change look at 1, 4 and 9 mountains with long names, at 360 and 1280 px.
- The home page shows the first two photos of the gallery, whatever the club uploads. Check `.hero::after` with a white photo at 360, 768 and 1280 px: the text must stay readable (contrast 4.5).
- Every field for photos is `photo_field` from `macros.html`: the limit stands next to it and `site.js` makes the photos smaller (2000 px) before they are sent. What the browser cannot open, like HEIC in Chrome, goes as it is, the server makes it smaller anyway.
- `@media print` turns the colours around for every page. The list of participants must fit on one page of A4 with 45 people: check it with `page.pdf()`.

**Pitfalls**

- `field(..., required=false)` writes `required="False"`, and for a browser that means required. Give `none` instead: `required=true if ... else none`. The same for every attribute without a value.
- Arrow keys change a closed `<select>` at every step, so `data-submit` sends the form only when the person leaves the list. What the list shows and what is sent must never differ: on `/book` that would be a request for another trip. Test it with two presses, not one.
- `t.copy`, `t.items`, `t.get`, `t.keys`, `t.values`, `t.pop`, `t.update` in Jinja return dict methods, not texts. Pick another key, like `copy_text`.
- Read `input.form` before `replaceWith`: a detached input has no form.
- `input[type=file]` is wider than a phone unless it has `width: 100%`.
- Instagram links (`ig.me`) cannot carry text. The button copies the text and opens the chat.
- `.big` is also a heading style (narrow letters). Text inside a `.big` block that is not a heading sets `font-stretch` and `line-height` back.
- The header in Armenian needs 1190 px for a visitor, and a new menu item may not fit. Helpers and the club see no WhatsApp and Instagram buttons there, their own items take that place. Check the header at 1221 px in `hy`, as a visitor and with both logins.
- Without JavaScript the phone header shows the whole menu. Check it at 360 px after every change of the header.
- Clipboard needs https or localhost. Without it the script selects the text.
