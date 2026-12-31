# aktivup

Website of the Aktiv Up hiking club in Armenian, Russian and English.
Open since 30 December 2026: **https://aktivuphiking.com**

- Visitors: trips, booking through WhatsApp or Instagram, calendar, news, gallery. After an update the site shows once what is new.
- Club: bookings, seats, queue, list of participants, trips, news, photos, the text about the club, helpers. An email about every new request.
- Helpers: a simple page to add events and news.

Built with Python 3.15, uv, Flask, Jinja and SQLite. Works without JavaScript.

## Start

You need only [uv](https://docs.astral.sh/uv/). It installs Python by itself. The commands are the same on Windows, macOS and Linux.

```
uv sync
uv run flask --app aktivup set-password
uv run aktivup
```

- Site: http://127.0.0.1:8000
- Club: http://127.0.0.1:8000/admin
- Helpers: http://127.0.0.1:8000/events

Notes:

- A new site is empty, only the contacts of the club are there. Trips, photos and news are added in `/admin`.
- The first two photos of the gallery are also on the home page. The text about the club and its own photo instead of the second one: Admin → About the club.
- Fonts are part of the site, their licence is in `src/aktivup/static/fonts/OFL.txt`.
- uv does not know Python 3.15.3: run `uv self update`.
- Monitoring: `/healthz` answers `ok`, or error 503 when the site cannot save bookings. The reason is in the log.
- Development with reload: `uv run flask --app aktivup run --debug`

## Who can do what

| | Address | Login | Can do |
|---|---|---|---|
| Visitor | `/` | none | book, see and cancel their own request |
| Helper | `/events` | personal code | add, edit and repeat their own events, write and edit their own news |
| Club | `/admin` | password | everything |

- The club creates a code in Admin → Helpers. It is shown once.
- Helpers never see bookings, names or phone numbers.
- An event or a news post of a helper appears on the site at once. The club can hide or delete it.
- News can be written in one language, translations are optional.

## How a booking works

1. A visitor chooses a trip and seats, then presses WhatsApp or Instagram.
2. The seats are held at once. No free seats: the request joins the queue.
3. The visitor sends the prepared message to the club.
4. The club confirms the request and marks the payment.
5. A seat becomes free: the club sees "Give the seat" next to the first person in the queue.
6. Before the trip the club prints the list of participants or takes it as a table (CSV).

- The club gets an email about new requests and cancellations, also when step 3 did not happen. The address is in Admin → Settings. Letters have no names or phones and go out only in Cloudflare.
- The site never writes to visitors by itself and does not take card payments.

## Settings

Copy `.env.example` to `.env`, then start with `uv run --env-file .env aktivup`.
All commands need the same: `uv run --env-file .env flask --app aktivup backup`. Without it they take the database in `instance/`.

| Variable | Default | Meaning |
|---|---|---|
| `AKTIVUP_DATA` | `instance/` | database, uploaded photos, secret key |
| `AKTIVUP_DEMO` | `1` | "sample site" line, hidden from search engines |
| `AKTIVUP_PROXY` | `0` | `1` behind Cloudflare with https |
| `AKTIVUP_HOST` | `127.0.0.1` | address |
| `AKTIVUP_PORT` | `8000` | port |

## Data

This is about the site on a computer or a server. For Cloudflare see Server.

- Names and phones are deleted 2 days after a trip. Another number: Admin → Settings. Empty: never.
- Uploaded photos lose everything hidden inside, like the place. Phones get a smaller copy.
- Backup: `uv run flask --app aktivup backup [folder]`, the site keeps working. Without a folder the zip goes to `instance/backups/`: copy it to another disk.
- Restore: stop the site, then `uv run flask --app aktivup restore <zip>`. The current data is first saved to `instance/backups/`, delete that zip when everything is fine.
- Everything is as on the day of the copy again: the old password and helper codes, deleted requests and photos. If you changed the password or codes because of a leak, change them again at once.
- The database is broken and commands fail: move `aktivup.db*` out of `instance/`, then restore.
- The zip has names and phones inside. Keep it private and delete it after 30 days: the site promises this to visitors.
- A copy got into wrong hands: set a new password, a weak one can be guessed from the copy. Codes of helpers and links of visitors cannot be read from it. Only a copy made before 0.19.0 has the links: delete such copies.
- Update: replace everything except `instance/`. The database updates itself at the start.
- `instance/` needs a permanent disk. Never put it in git.

## Server

- The site runs in Cloudflare Workers, without a server. Update it: `uv run --directory worker pywrangler deploy`
- Try the site as in Cloudflare (needs [Node.js](https://nodejs.org)): copy `worker/.dev.vars.example` to `worker/.dev.vars`, fill it in, then `uv run --directory worker pywrangler dev`
- Check all of it at once, with temporary data: `uv run python scripts/check_worker.py`
- Backup in Cloudflare: it keeps every change for 30 days. Return the database to an earlier moment: `uv run python scripts/return_database.py "2026-12-29 18:00"`
- Spare way, Ubuntu or Debian: the steps to install and update are in [deploy.md](.claude/rules/deploy.md), section Server.
- The site starts after a reboot and restarts when it does not answer.
- Domain of a server and https: section Cloudflare in the same file. No open ports.
- Check the published site: `uv run python scripts/check_live.py https://aktivuphiking.com`

## Release

- [x] https is on and `AKTIVUP_PROXY=1`, `scripts/check_live.py` says OK
- [x] The club agreed
- [x] The site is on its domain with a new, empty database, `AKTIVUP_DEMO=0`
- [ ] The club has its password and adds trips, photos and news
- [x] The club gave the packing list and the words about payment
- [x] The club chose when names and phones are deleted: 2 days after the trip
- [x] The club takes care that people on photos agree

All open work is in [TASKS.md](TASKS.md), as epics: one epic is one session.

## Checks

```
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

GitHub Actions runs the same checks for pull requests and pushes to `main`.

## AI agents

- Works with Claude Code, Gemini CLI and Antigravity. Open the folder and start.
- Rules: `CLAUDE.md` = `GEMINI.md` = `AGENTS.md`. Shared memory: `MEMORY.md`.
- Edit rules, skills or subagents in any of the tools, the copies follow: `uv run python scripts/agents_sync.py`

## Files

```
src/aktivup/   application, templates, texts, styles
tests/         tests
scripts/       tools for AI agents, check of the published site
worker/        the site in Cloudflare Workers
deploy/        systemd services for a Linux server: site and tunnel
instance/      data, created at the first start
```
