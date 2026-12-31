---
description: "Design system, templates, JavaScript and browser pitfalls"
trigger: glob
globs: "src/aktivup/templates/**, src/aktivup/static/**"
---
# Frontend

**Design**

- Logo colours only: black, lime `#cbf222`, white, and their shades. Use the variables in `:root` of `site.css`, no new colours. The one exception is `#ffb4a0` for errors.
- Lime is a background with black text, or an accent on black. Never white text on lime.
- One font for everything, also the logo, forms, print and `share.png`: Google Sans, weights 400 to 700. Headings: 700 and `letter-spacing: -.025em`, on phones the first screen has `-.05em`: with it "Каждую неделю" stays one line at 390 px.
- Fonts are files in `static/fonts/`, one per alphabet, stored by browsers for a year: a changed font needs a new file name, in `site.css` and in the preload list of `base.html`. The arrows ← → are cut out of the file `symbols` of the npm package: `pyftsubset google-sans-symbols-wght-normal.woff2 --unicodes=U+2190,U+2192 --flavor=woff2 --layout-features=`. A test looks for every letter of the site in the fonts.
- `ccmp` of the font is off on the whole page, otherwise ՞ covers the letter before it. The club writes the meeting point and the plan in Armenian, and they are also read on the Russian page: `:lang(hy)` alone is not enough. The line stands after `body`, because `font` resets it.
- Buttons are `.btn` with `.outline`, `.black`, `.black-outline`, `.small`. Touch targets are at least 46 px high.
- Breakpoints: 1220, 1020, 940 and 600 px. Check every change at 360 px wide.
- Show keyboard focus, label every field, tie an error to its field and give the wrong field `autofocus`. After a change walk the booking path with Tab, also at 360 px: focus must never hide under the header or the bar with chats.
- A link in a chat shows `about` and `shared` of the page, see `base.html`. Chats show no SVG and maybe no picture over 300 KB: `links.preview` and `images.SIZES`.

- A photo is `<img {{ file|photo('sizes') }} alt="">`. `sizes` is the width the picture takes, with `object-fit: cover` the width of the whole picture, not of the frame. The phone chooses between 960 and 1600 px by it and never takes a file narrower than `sizes` × density: `74vw` on phones gives the small copy up to 430 px at 3x, `100vw` never does. Measure `img.currentSrc` after a change.

**Templates and JavaScript**

- The page works without JavaScript. `site.js` only adds comfort. `[data-nojs]` and `[data-js]` show the right version. `blocking="render"` holds the first paint until the script is there, otherwise these parts move a page that is already shown.
- No inline scripts and no `onclick`. Behaviour is attached through `data-*` attributes.
- No `style=` in tags, the browser blocks it (`CSP`). Values from the database go to `<style nonce="{{ nonce() }}">` in the `head` block, see `hikes.html`.
- "What is new" is a native `popover`: Escape, a press outside and the button in the footer work without JavaScript. `site.js` only opens it when the server wrote `data-fresh`, see `changes_are_new` in `__init__.py`. It stays closed on pages where people are busy: booking, request, Admin, events, errors. An old browser does not know `:popover-open`: the window is hidden and the button too.
- A popover takes presses from the moment it opens, also while it is transparent: no `transition-delay` there. `autofocus` on it moves the focus inside, otherwise the keyboard scrolls the page behind it. It must not take the focus from a wrong field, see `/book` with an error.
- One stylesheet, one script, no build step, no framework.
- The site starts empty: every list needs a text for "nothing yet". `test_empty.py` opens such pages.
- The picture of peaks is an `<svg>` drawn by `peaks.py` from the trips with the mark `peak`, a height and a date. After a change look at 1, 4 and 9 mountains with long names, at 360 and 1280 px.
- The home page shows the first two photos of the gallery, whatever the club uploads. The second one stands next to the text about the club, until the club gives that text its own photo in `/admin/story`. Check `.hero::after` with a white photo at 360, 768 and 1280 px: the text must stay readable (contrast 4.5).
- Every field for photos is `photo_field` from `macros.html`: the limit stands next to it and `site.js` makes the photos smaller (2000 px) before they are sent. What the browser cannot open, like HEIC in Chrome, goes as it is, the server makes it smaller anyway.
- `@media print` turns the colours around for every page. The list of participants must fit on one page of A4 with 45 people: check it with `page.pdf()`.

**Motion**

- Everything that moves is in the last section of `site.css`, inside `@media screen and (prefers-reduced-motion: no-preference)`. In `site.js` only `move()` calls `animate`. Tests check both.
- Start fast, stop softly: `--ease`. `--spring` only for flags, buttons and ticks. A press 120 to 200 ms, an appearance 500 to 900 ms, a shift 24 to 40 px, a step of a cascade 60 to 140 ms, the picture of peaks at most 3 seconds. Once per opened page, nothing endless. `/admin` and `/events` only answer to a press.
- Move only `transform`, `translate`, `scale`, `opacity`, `clip-path`, `stroke-dashoffset`. The photo on the first screen is visible from the first frame.
- Only the script hides, and only what is below the screen: class `wait`, then `go` when the scroll reaches it, `after-1` to `after-5` for neighbours that come together. Printing and the keyboard show it at once. `transition` belongs to `.go`, otherwise hiding is animated too.
- `var()` without a value cancels the whole `transition` without a word: `var(--n, 0)`. `clip-path: none` cannot be animated, the end is `inset(0)`.
- Pages change by View Transitions. The permission is in the `<head>` of `base.html`: from `site.css` Chrome sometimes read it too late, 1 or 2 pages of 16 opened without the transition. Other browsers open the page as usual.
- During a transition the browser gives no clicks to the page, `pointer-events` does not help. The first press ends the transition, and `site.js` passes the click on. A browser without `document.activeViewTransition` cannot end it, so there pages change at once.
- A pressed button gets smaller, its `::after` keeps the place under the cursor. In the gallery only the tiles on the screen get a name: with a hundred names a phone thinks for a second.
- A photo has the same `view-transition-name` in the card and in the post. Two elements with one name on a page cancel the transition.
- `scroll()` for the photo that lags behind, never `view()`: `.hero`, `.cover`, `.range` have their own `overflow`, and `view()` takes them instead of the page.
- Checking: when everything has stopped, a picture of the page must be equal to one with reduced motion (Chrome with `--disable-lcd-text`). To look into the middle: `document.getAnimations()`, `pause()`, `currentTime`. The policy forbids `eval`, so `wait_for_function` of Playwright does not work.

**Pitfalls**

- `field(..., required=false)` writes `required="False"`, and for a browser that means required. Give `none` instead: `required=true if ... else none`. The same for every attribute without a value.
- Arrow keys change a closed `<select>` at every step, so `data-submit` sends the form only when the person leaves the list. What the list shows and what is sent must never differ: on `/book` that would be a request for another trip. Test it with two presses, not one.
- `t.copy`, `t.items`, `t.get`, `t.keys`, `t.values`, `t.pop`, `t.update` in Jinja return dict methods, not texts. Pick another key, like `copy_text`.
- Read `input.form` before `replaceWith`: a detached input has no form.
- `input[type=file]` is wider than a phone unless it has `width: 100%`.
- Instagram links (`ig.me`) cannot carry text. The button copies the text and opens the chat.
- `.big` is also a heading style. Text inside a `.big` block that is not a heading sets `letter-spacing` and `line-height` back.
- The header in Armenian needs 1190 px for a visitor, and a new menu item may not fit. Helpers and the club see no WhatsApp and Instagram buttons there, their own items take that place. Check the header at 1221 px in `hy`, as a visitor and with both logins.
- A phone on its side is 320 px high: the open menu scrolls by itself there. Check it at 667x320.
- Removing a class does not stop a transition that already runs: `reveal()` in `site.js` also cancels it, otherwise the keyboard stands on something invisible.
- Without JavaScript the phone header shows the whole menu. Check it at 360 px after every change of the header.
- Clipboard needs https or localhost. Without it the script selects the text.
