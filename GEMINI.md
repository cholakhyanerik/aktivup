# aktivup: rules for AI agents

`CLAUDE.md`, `GEMINI.md` and `AGENTS.md` are three copies of one text. Edit any of them, the hooks copy it to the others.

**Start of every session:** read `MEMORY.md` (one memory for Claude and Gemini) and `TASKS.md`, `check` the private copy (below).
**End of every task:** run the `finish-task` skill.

## Project

Website of the Aktiv Up hiking club: trips, bookings, news, gallery, a club admin area and a page for helpers.
Flask, Jinja and SQLite on Python 3.15, managed by uv. The server renders the HTML, JavaScript is optional.

```
uv sync                                    install everything
uv run aktivup                             run the site on http://127.0.0.1:8000
uv run flask --app aktivup run --debug     development server with reload
uv run pytest                              tests
uv run ruff check . && uv run ruff format --check .
uv run python scripts/check_worker.py      check the site in a local Cloudflare Worker
uv run python scripts/return_database.py   return the database in Cloudflare to an earlier moment
uv run python scripts/agents_sync.py       copy and check the agent files
```

## Private copy

Files that git ignores have a private copy in `dev/aktivup` on the owner's Google Drive. One script for all projects makes it, it lies beside the copies. In the root of the project:

```
uv run --no-project python "G:/My Drive/dev/private_sync.py" check .     or save, or restore
```

- **Start of a session: `check`**, before anything creates files here. Files are missing because the computer is new: `restore`.
- **End of a session: `save`**, if those files changed. Its last line goes into the report.
- An error, or no Drive (then the script does not open): say so in the report. On another computer the letter may differ, and the folder may be called «Мой диск».
- The owner wants this copy, keys included. Never print what is in the files, never commit them, never share the folder.

## Rules

1. **Python version = system version.** When the system Python is newer, update `.python-version`, `requires-python` and ruff `target-version`. Why: one version everywhere, no "works on my machine".
2. **Dependencies first.** Start work by checking for updates (`update-deps` skill). If there are any, update and adapt the code. Why: small updates are easy, old ones become a project of their own.
3. **Optimized code, always.** Fewer queries, fewer passes, no needless work or packages. Why: the site must stay fast on a phone and cheap to host.
4. **New code never breaks old code.** All tests pass, old databases still open, old links still work. Why: real bookings live in this app.
5. **`TASKS.md` is a board of epics (Jira/Trello style), not of many small tasks.** No file: create it. One epic is one large finished part of the project with everything about it inside: the goal, what to do, when it is ready. It fits into one session: a session takes one epic and finishes it completely, never half. A new project starts with the epics needed for version 1.0. Every session: update and improve epics, delete finished ones. In all other rules "task" means an epic. Why: anyone can continue from the board alone, and nothing is left half done.
6. **A bug found during a task is fixed in the same session**, it does not become a task. New ideas and improvements go into an epic in `TASKS.md`, which is always up to date. Why: known bugs must not pile up.
7. **After every task** update `CHANGELOG.md`, the version, `README.md` and improve this file. Always in English. Why: the next session starts from the documents, not from guesses.
8. **Commit and push after every task, without asking.** GitHub CLI access is available. Why: finished work must not stay on one computer.
9. **Security is a top priority.** The repository is public: no secrets, personal data or recognisable faces in git. No personal data in logs, check every input, keep CSRF and access checks. Why: the database holds names and phone numbers.
10. **Clean up after the push.** Delete temporary files, screenshots, scratch scripts and unused code. Why: garbage gets mistaken for the project.
11. **Save GitHub Actions minutes.** One short job, path filters, cancelled duplicates, no schedules. Run checks locally before the push. Why: many of the owner's repositories share one free limit.
12. **Independence.** Always rely on yourself. Do not ask anyone and do not wait for an answer. Do not hand tasks to the user (do not ask them to do something by hand). Do everything that has to be done yourself. If something is unclear, choose the most reasonable option, briefly write down what you decided and why, and go on. Decisions go to `MEMORY.md`.
13. **Create subagents, hooks and skills** when work repeats. Subagents always use the model and effort of the current session: `model: inherit`, no `effort`. Why: the owner chooses the quality once, for everything.
14. **Three languages by default: AM, RU, EN** (`hy`, `ru`, `en`). Every visible text exists in all three. Why: the club has members and guests who read only one of them.
15. **Follow the design of the project** and improve UI/UX when possible. Why: the site must look like one product.
16. **Web projects live on Cloudflare**: the owner buys the server and the domain there. Consider it in every hosting decision. Why: one place for DNS, HTTPS and billing.
17. **Keep this file short:** about 200 lines, 400 at most (more fails the hook and the tests). Only these rules, the architecture and pointers. Details go to `.claude/rules/*.md` and `.agents/rules/*.md`, which load only for matching files, never through `@import`. History goes to `CHANGELOG.md` and git. `README.md` is short lists too. Why: a long file costs tokens in every session and gets ignored.
18. **The owner has a Microsoft Store developer account** with a published app. Why: if a project becomes a Windows app, it can be published there.
19. **Best practices of the language, always.** Modern Python, standard library first, clear names, small functions. Why: simple code is the cheapest to change.
20. **The project starts on a clean computer by the instruction, without guessing.** `README.md` has the section "Clean computer": programs with versions, commands in order (clone, `restore`, install, start), how to check that everything works, no secrets. A new program, version or step: change the section in the same session. A new project lives in `C:\dev` and goes at once into `G:\My Drive\dev\POSLE-FORMATIROVANIYA.txt`, step 3: into the clone command and into the `restore` command. A deleted project leaves both. Only GitHub and Google Drive count as copies, OneDrive does not. A database with personal data of other people (names, phones) stays outside the project folder, otherwise `save` takes it to the Drive. Why: computers get formatted, and nobody remembers the steps.

## Architecture

```
browser ── Cloudflare ─┬ waitress ────────┬─ Flask app (src/aktivup/)
                       └ worker/entry.py ─┘
                                      ├─ views/public.py   visitors: trips, booking, news, gallery, .ics
                                      ├─ views/admin.py    the club, password, /admin
                                      ├─ views/events.py   helpers: events and news, personal code, /events
                                      ├─ views/health.py   /healthz for the server and monitoring
                                      ├─ forms.py          reads the trip and news forms for both areas
                                      ├─ store.py          rules: seats, queue, trips, news, photos, helpers
                                      ├─ db.py             SQLite connection, atomic, migrate
                                      ├─ durable.py        the same for the database in Cloudflare
                                      ├─ links.py          WhatsApp, Instagram, Google Calendar, .ics
                                      ├─ letters.py        emails to the club about requests, only in Cloudflare
                                      ├─ peaks.py          draws the picture of peaks from the trips
                                      ├─ i18n.py           languages, dates, plurals, phones
                                      ├─ images.py         checks and shrinks uploaded photos
                                      └─ bucket.py         the same for photos in Cloudflare
```

- Views read the request and render. Rules live in `store.py`, SQL in `store.py` and `db.py` only.
- `templates/` is Jinja, `static/` has one stylesheet and one script, `locales/*.json` has all texts.
- `~/.aktivup/` (database, uploads, secret key) is created on the first run, outside the project (rule 20).
- Two ways to run the same code: waitress on a computer, one Durable Object in Cloudflare (`worker/`). Everything must work in both, only letters need Cloudflare.
- One process, nothing important in its memory: in Cloudflare it falls asleep without visitors.
- The site never writes to visitors by itself. It prepares text, a person sends it in WhatsApp or Instagram. Only the club gets emails, without names and phones.

## Where the details are

Path rules load by themselves in Claude Code and Antigravity. In Gemini CLI open the file before touching its area.

| Rules file (`.claude/rules/`, `.agents/rules/`) | Open it before you change |
|---|---|
| `python.md` | any Python file |
| `data.md` | `store.py`, `db.py`, `durable.py`, `bucket.py`, `letters.py`, `limits.py`, `schema.sql` |
| `security.md` | `worker/`, `views/`, `__init__.py`, `forms.py`, `limits.py`, `images.py`, `bucket.py`, `letters.py` |
| `frontend.md` | `templates/`, `static/` |
| `texts.md` | `locales/`, `i18n.py`, `links.py` |
| `tests.md` | `tests/` |
| `deploy.md` | `worker/`, `deploy/`, `scripts/check_live.py`, `scripts/check_worker.py`, `.github/`, `pyproject.toml`, `cli.py`, `.env.example` |
| `agent-files.md` | this file, `.claude/`, `.agents/`, `.gemini/`, `scripts/` |

- Skills: `finish-task`, `update-deps`, `check-site`.
- Subagents: `code-reviewer`, `security-reviewer`, `ui-reviewer`.
- Hooks: one script, `scripts/agents_hook.py`, for all tools.
- A new feature or pitfall goes to the rules file of its area, not here.
- Do not use the private memory of a tool (Claude auto memory, Gemini `save_memory`). Write to `MEMORY.md`.
