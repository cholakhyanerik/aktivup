---
description: "How tests are written here"
trigger: glob
globs: "tests/**"
---
# Tests

- Test what a person sees or does: open a page, send a form, read the result. Do not test private functions.
- `visitor` is a browser without login, `club` is logged in, `helper` has a personal code (`make_helper(name)` for one more), `rows()` returns the bookings.
- `real_server(ask)` runs `cli.main()` on the real waitress, for what the test client skips: proxy headers, connections.
- `test_deploy.py` checks the systemd units, but only where systemd is installed, that is on GitHub.
- `Browser.post` adds the CSRF key by itself.
- `scrypt` is slow on purpose: take `PASSWORD_HASH` from `conftest.py`, do not hash the password in every test.
- `app` has the sample trips and photos of `fill()`. `empty_app` is the site right after the launch, `test_empty.py` uses it.
- Every test has its own database in `tmp_path`. `instance/` is never touched.
- Dates come from `store.today()`. A fixed date breaks the tests a month later.
- A fixed bug gets a test that failed before the fix.
- `limits.check` is off while testing, only the `clock` fixture in `test_limits.py` turns it on.
- `test_agents.py` checks the agent files: size, equal copies, frontmatter, hooks.
