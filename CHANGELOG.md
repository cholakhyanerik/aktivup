# Changelog

Newest first. Versions follow [Semantic Versioning](https://semver.org).

## 0.11.1 - 2026-12-28

### Fixed

- A photo deleted by the club leaves Cloudflare within an hour, not within a year.
- Private links of visitors no longer get into the log of the server when a request fails.
- `scripts/check_live.py` no longer says OK when the login page is broken. It also checks that Cloudflare stops a flood of requests.

### Changed

- Steps for the domain: the site is opened last, when https and all protection already work. New steps against slow requests and for a leaked token.

## 0.11.0 - 2026-12-28

### Added

- Cloudflare Tunnel as a service in `deploy/`: the site gets its address without open ports on the server. Steps and settings of the domain are in the deploy rules. Checked on Ubuntu 26.04 with a temporary tunnel, not with a real domain yet.
- `scripts/check_live.py`: checks the published site from outside, https, cookies, foreign scripts, limits for each visitor.

## 0.10.0 - 2026-12-28

### Added

- Files for a Linux server in `deploy/`: the site starts after a reboot, comes back 5 seconds after a crash and is restarted when it does not answer. Only the site can read its data.
- Steps to install, update and restore on a server. Checked on Ubuntu 26.04.

### Changed

- The server accepts 500 open connections instead of 100, so a burst of visitors does not hide the site from the check.

## 0.9.0 - 2026-12-28

### Added

- Page `/healthz` for the server and monitoring: `ok` when the site can save a booking, error 503 when the database is broken, missing, locked or read-only. The reason is only in the log.

## 0.8.0 - 2026-12-28

### Added

- Command `flask restore`: brings back the database and photos from a zip of `flask backup`. It shows how many requests are on the site and in the copy, asks first, and saves the current data to `instance/backups/`, so a restore can be undone. A damaged or foreign zip changes nothing. Names and phones whose period has passed do not come back.

## 0.7.0 - 2026-12-28

### Added

- Command `flask backup`: the database and photos in one zip, while the site keeps working.
- Booking: the text under the form says that deleted data stays in backup copies until the club deletes them.

## 0.6.0 - 2026-12-28

### Added

- Settings: the club chooses how many days after a trip names and phones are deleted. The requests stay, so seats and payments are still counted. While the field is empty, nothing is deleted. The period has its own form and asks before saving, because deletion cannot be undone.
- Booking: the text under the form names this period.

### Fixed

- A deleted name or phone number no longer stays inside the database file. The first start cleans what older versions left there.

### Changed

- Helpers: a past event with requests can no longer be edited, only repeated. A new date would keep the phone numbers longer.
- Trip dates: at most three years ahead. An upcoming trip with requests cannot be moved to a past date.

## 0.5.0 - 2026-12-28

### Added

- Booking: a short text under the form says what personal data the site stores, why, who sees it, for how long and how to have it deleted. In Armenian, Russian and English.

## 0.4.0 - 2026-12-28

### Added

- Security: behind Cloudflare the browser remembers for a year that the site opens only over https (`Strict-Transport-Security`). Without `AKTIVUP_PROXY=1` nothing changes.
- Tests: a request through the real server, not only through the test client.

### Fixed

- `AKTIVUP_PROXY=1` had no effect with `uv run aktivup`: the server removed the headers of the proxy. All visitors would share one spam limit, and links for helpers would start with `http://`.
- The link in the message for a helper always has the address of the site. A forged `X-Forwarded-Host` is ignored.
- Limits for logins and bookings count a whole IPv6 network (/64) as one visitor. Before, a new address for every attempt went around them. Old counters no longer stay in memory.

## 0.3.0 - 2026-12-28

### Added

- Security: the browser runs only the files of the site and Google Fonts (`Content-Security-Policy`). A script or style from outside is blocked.
- Tests: the exact policy, and that no template contains anything it blocks.

### Changed

- Trips: the positions of the peak labels moved from the tags to one style block with a one-time key. The page looks the same.
- Checked on Windows: tests, the site and the agent hooks work there.

### Fixed

- Trips: a tap on the flag or the top of a peak opens the trip, as the text promises. Before, only the label did.
- Trips on a phone: peak labels are high enough for a finger, Armenian labels do not touch the mountains or the edge of the picture.

## 0.2.2 - 2026-12-27

### Fixed

- Gallery with two photos: a tap enlarges the photo again. With one photo there is no hint about tapping.
- Gallery: all captions have the same letters and height, an enlarged photo no longer hides under the header.
- Phone without JavaScript: the menu is under the logo in full width and does not follow the page, the useless menu button is hidden.

## 0.2.1 - 2026-12-27

### Changed

- The project is on GitHub in a public repository.
- Two photos with faces are out of the site and the repository until the club allows them. The home page shows the sunset photo with its own caption instead.

### Added

- A test that every picture on the pages is in the project.

## 0.2.0 - 2026-12-26

### Added

- Rules for AI agents: `CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, with path rules in `.claude/rules/` and `.agents/rules/`.
- One memory for all agents: `MEMORY.md`.
- Skills `finish-task`, `update-deps`, `check-site` and subagents `code-reviewer`, `security-reviewer`, `ui-reviewer`.
- `scripts/agents_sync.py`: an edit made by Claude reaches Gemini and the other way round.
- Hooks for Claude Code, Gemini CLI and Antigravity: shared memory at the start, protection of bookings, formatting, checks at the end.
- Task board `TASKS.md` with the way to version 1.0, this changelog.
- GitHub Actions check, made to save free minutes.

### Changed

- `README.md` is in English and in short lists.
- Dependencies checked: all are the latest versions, the lock file is in the newest format.

## 0.1.0 - 2026-12-26

### Added

- Site in Armenian, Russian and English: home, trips, trip page, booking, gallery.
- Seats and queue: two bookings cannot take one seat.
- Ready messages for WhatsApp and Instagram, Google Calendar links and `.ics` files.
- Club area `/admin`: bookings, trips, photos, helpers, settings.
- Page `/events`, where helpers with a personal code add and edit their own events.
