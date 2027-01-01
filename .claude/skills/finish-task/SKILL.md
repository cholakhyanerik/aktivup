---
name: finish-task
description: Close a finished task. Use it at the end of every task, before the final answer - checks, changelog, version, README, TASKS.md, shared memory, commit, push and cleanup.
---
# Finish a task

A task is an epic from `TASKS.md`. Everything in its "Done when" must be true: finish the rest first, do not close half of it.

1. **Checks.** `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`. Changed `worker/`, `db.py`, `durable.py`, `schema.sql` or `static/`: also `uv run python scripts/check_worker.py`. Fix everything, also bugs you noticed on the way.
2. **Review.** Changed Python: `code-reviewer`. Changed access, forms or uploads: `security-reviewer`. Changed pages: `ui-reviewer` and the `check-site` skill.
3. **Version** in `pyproject.toml`: fix = patch, feature = minor. Then `uv lock`.
4. **`CHANGELOG.md`**: a new entry on top, what changed for people first.
   What a visitor can notice also goes to `src/aktivup/locales/changes.json`, in all three languages, with the same version and day: the site shows it by itself after the update. How to write it: `texts.md`. Nothing to notice: no entry there.
5. **`README.md`**: only if running, settings or features changed. Short lists.
   A new program, version or step: correct the section Clean computer and follow it once in a new clone (rule 20), every part in a new PowerShell window: it opens in the home folder, not in the project. Set `AKTIVUP_DATA` to a new temporary folder first: all clones share the real `~/.aktivup/`.
6. **`TASKS.md`**: delete the finished epic, put new ideas into the epic they belong to, make two epics of one that does not fit into a session.
7. **`MEMORY.md`**: decisions and facts that the code does not show.
8. **Rules**: a new pitfall goes to the rules file of its area. Main files change only when a rule or the architecture changes.
9. `uv run python scripts/agents_sync.py` prints `Agent files: OK`.
10. **Commit and push** without asking. English message: `feat: ...`, `fix: ...`, `docs: ...`. Look at `git status` first: no `.env`, databases, screenshots or temporary files.
11. If the push started a check, wait for it once with `gh run watch`. Fix a red check now.
12. **Clean up**: temporary files, test databases, merged branches. Files that git ignores changed: `save` the private copy (`CLAUDE.md`), its last line goes into the answer.
