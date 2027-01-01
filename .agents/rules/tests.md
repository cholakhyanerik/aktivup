---
description: "How tests are written here"
trigger: glob
globs: "tests/**"
---
# Tests

- Test what a person sees or does: open a page, send a form, read the result. Do not test private functions.
- `visitor` is a browser without login, `club` is logged in, `helper` has a personal code (`make_helper(name)` for one more), `rows()` returns the bookings.
- `real_server(ask)` runs `cli.main()` on the real waitress, for what the test client skips: proxy headers, connections.
- `meanwhile(browser.post, url, form)` sends another form while the site handles the next one for news or the text about the club: what two people save at once must not get lost.
- `photos(app)` from `conftest.py` gives the uploaded photos without the small copies.
- `test_bucket.py` plays the Worker around Flask: Pillow instead of Images, a dictionary instead of R2.
- `test_letters.py` plays the mail of Cloudflare: `post.deliver()` returns the letters that went out.
- `test_durable.py` runs the site on `durable.Database` with a false `storage` that has the rules of Cloudflare. The real Worker is checked by `scripts/check_worker.py`: run it after changes in `worker/`, `db.py`, `durable.py`, `bucket.py`, `limits.py`, `schema.sql` or `static/`. It sends forms byte for byte as browsers do: `encode_multipart` of werkzeug writes empty fields in another way, and Cloudflare misreads them. It is not on GitHub, to save minutes.
- Everything on Python 3.14, with `PYTHONPATH=src` (Windows PowerShell: `$env:PYTHONPATH = "src"`): `uv run --no-project --python 3.14 --with flask --with pillow --with waitress --with pytest pytest`.
- An old database in a test: `BEFORE_0_19` from `conftest.py` brings back the tokens, for versions before 0.17.0 also `DROP TABLE schema_version` and the old `PRAGMA user_version`.
- The whole suite takes a minute. In eight parts at once it takes half: different files, each part with `-p no:cacheprovider`.
- `test_deploy.py` checks the systemd units, but only where systemd is installed, that is on GitHub.
- `Browser.post` adds the CSRF key by itself.
- `scrypt` is slow on purpose: take `PASSWORD_HASH` from `conftest.py`, do not hash the password in every test.
- `app` has the sample trips and photos of `fill()`. `empty_app` is the site right after the launch, `test_empty.py` uses it.
- Every test has its own database in `tmp_path`. The real data in `~/.aktivup/` is never touched.
- Dates come from `store.today()`. A fixed date breaks the tests a month later.
- Ids and keys on a page are random: never look for two or three digits or letters in it, look for the whole phone or text.
- A fixed bug gets a test that failed before the fix.
- `limits.check` is off while testing, only the `clock` fixture in `test_limits.py` turns it on.
- `test_share.py` looks for every letter of the site in the font files: Pillow reads `woff2`, no package for fonts is needed. `test_motion.py` reads `site.css` and `site.js` as text, how it looks is checked in Chrome.
- `test_agents.py` checks the agent files: size, equal copies, frontmatter, hooks.
