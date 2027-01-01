# aktivup

Website of the Aktiv Up hiking club in Armenian, Russian and English.
Open since 30 December 2026: **https://aktivuphiking.com**

- Visitors: trips, booking through WhatsApp or Instagram, calendar, news, gallery. After an update the site shows once what is new.
- Club: bookings, seats, queue, list of participants, trips, news, photos, the text about the club, helpers. An email about every new request.
- Helpers: a simple page to add events and news.

Built with Python 3.15, uv, Flask, Jinja and SQLite. Works without JavaScript.

## Clean computer

From an empty computer to the running site. Git and uv are enough to run it, the rest is for work on the project.

| Program | Version | What for |
|---|---|---|
| [Git](https://git-scm.com) | 2.31 or newer | the code |
| [uv](https://docs.astral.sh/uv/) | 0.13.15 or newer | Python and all packages |
| Python | 3.15.3 | the site, uv installs it by itself |
| [GitHub CLI](https://cli.github.com) | 2.0 or newer | sign in to GitHub, clone, push |
| [Node.js](https://nodejs.org) | 22.19.0 or newer | the site as in Cloudflare, its check and update |
| Google Drive | any | private files, only for the owner |

Commands for PowerShell, in this order. On macOS and Linux take the programs from their sites and choose your own folder, the other commands are the same.

1. Programs. Then close PowerShell and open it again:

   ```
   winget install Git.Git astral-sh.uv GitHub.cli OpenJS.NodeJS.LTS Google.GoogleDrive
   ```

2. Sign in to GitHub and give Git a name for the commits. The owner also signs in to Google Drive and waits for the folder `G:\My Drive\dev`. The letter or the name may be different, for example `Мой диск`: then change step 4 too.

   ```
   gh auth login
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

3. The code. Without an account on GitHub the first line is `git clone https://github.com/cholakhyanerik/aktivup C:\dev\aktivup`

   ```
   gh repo clone cholakhyanerik/aktivup C:\dev\aktivup
   cd C:\dev\aktivup
   ```

4. Private files, before anything else creates files here. The last line says `[OK]`. Only for the owner, the site works without them:

   ```
   uv run --no-project python "G:/My Drive/dev/private_sync.py" restore .
   ```

5. Install, choose a password for `/admin` (at least 10 characters), start:

   ```
   uv sync
   uv run flask --app aktivup set-password
   uv run aktivup
   ```

The site keeps this window busy. A new PowerShell window opens in the home folder, and the commands of the project do not work there. So every time first:

```
cd C:\dev\aktivup
```

Everything works when:

- http://127.0.0.1:8000/healthz answers `ok`, and http://127.0.0.1:8000/admin takes the password.
- `uv run pytest` ends with `passed`, without `failed`. It takes a minute.
- `uv run python scripts/check_worker.py` writes `OK` in every line. It needs Node.js. The first run downloads a lot: if it stops on a slow network, repeat it.

After that, only to update the site in Cloudflare, the owner signs in there once. A page opens in the browser, allow the access on it:

```
cd C:\dev\aktivup
uv run --directory worker pywrangler login
```

Errors:

- "The system cannot find the file specified" or "Failed to spawn": PowerShell is in another folder, first `cd C:\dev\aktivup`.
- uv cannot find this Python: it is too old, `winget upgrade astral-sh.uv`.

## Start

In the folder of the project `uv run aktivup` starts the site, Ctrl+C stops it.

- Site: http://127.0.0.1:8000
- Club: http://127.0.0.1:8000/admin
- Helpers: http://127.0.0.1:8000/events

Notes:

- A new site is empty, only the contacts of the club are there. Trips, photos and news are added in `/admin`.
- The first two photos of the gallery are also on the home page. The text about the club and its own photo instead of the second one: Admin → About the club.
- Fonts are part of the site, their licence is in `src/aktivup/static/fonts/OFL.txt`.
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
All commands need the same: `uv run --env-file .env flask --app aktivup backup`. Without it they take the database in `~/.aktivup/`.

| Variable | Default | Meaning |
|---|---|---|
| `AKTIVUP_DATA` | `~/.aktivup/` | database, uploaded photos, secret key |
| `AKTIVUP_DEMO` | `1` | "sample site" line, hidden from search engines |
| `AKTIVUP_PROXY` | `0` | `1` behind Cloudflare with https |
| `AKTIVUP_HOST` | `127.0.0.1` | address |
| `AKTIVUP_PORT` | `8000` | port |

## Data

This is about the site on a computer or a server. For Cloudflare see Server.

- Everything is in `~/.aktivup/`, on Windows `C:\Users\<name>\.aktivup`. The site names the folder when it starts.
- Never keep data inside the project: names and phones would get into the private copy on Google Drive.
- Before 1.4.1 the data was in `instance/` in the project. The site still opens it there, but only while `~/.aktivup/` has no database. To move it, when there is no `~/.aktivup/` yet: stop the site, then `mv instance ~/.aktivup` in the project.
- Names and phones are deleted 2 days after a trip. Another number: Admin → Settings. Empty: never.
- Uploaded photos lose everything hidden inside, like the place. Phones get a smaller copy.
- Backup: `uv run flask --app aktivup backup [folder]`, the site keeps working. Without a folder the zip goes to `~/.aktivup/backups/`: copy it to another disk.
- Restore: stop the site, then `uv run flask --app aktivup restore <zip>`. The current data is first saved to `~/.aktivup/backups/`, delete that zip when everything is fine.
- Everything is as on the day of the copy again: the old password and helper codes, deleted requests and photos. If you changed the password or codes because of a leak, change them again at once.
- The database is broken and commands fail: move `aktivup.db*` out of `~/.aktivup/`, then restore.
- The zip has names and phones inside. Keep it private and delete it after 30 days: the site promises this to visitors.
- A copy got into wrong hands: set a new password, a weak one can be guessed from the copy. Codes of helpers and links of visitors cannot be read from it. Only a copy made before 0.19.0 has the links: delete such copies.
- Update: `git pull`, then `uv sync`. The database updates itself at the start.
- The data needs a permanent disk.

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
~/.aktivup/    data, created at the first start, outside the project
```
