---
name: update-deps
description: Update Python and all dependencies. Use it at the start of a work session and when the owner asks about versions.
---
# Update dependencies

1. System Python: `uv python list --only-installed`. If a newer stable version is installed than in `.python-version`, change `.python-version`, `requires-python` and ruff `target-version`.
   The same version goes to `README.md`, section Clean computer, with the first uv that knows it (releases of uv on GitHub). A new `wrangler` may need a newer Node.js there, a test compares both.
2. `uv tree --outdated --depth 1` shows what is behind.
3. `uv lock --upgrade`, then raise the minimums in `pyproject.toml` to the new versions and run `uv sync`.
   The same in `worker/`: `uv lock --upgrade --directory worker`, `uv run --directory worker pywrangler sync --upgrade`. The version of `wrangler` in `worker/package.json`, then `npm install` there. Set `compatibility_date` in `wrangler.jsonc` to a recent day, then run `scripts/check_worker.py`.
4. Major version: read its changelog and adapt the code.
5. `uv audit` reports known vulnerabilities. Fix them first.
6. Run the tests with warnings: `uv run pytest -W error::DeprecationWarning`.
7. Compare the pinned actions in `.github/workflows/` with the latest releases.
8. Nothing to update: change nothing and go on. Otherwise close it with `finish-task`.
