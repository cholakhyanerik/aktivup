# Changelog

Newest first. Versions follow [Semantic Versioning](https://semver.org).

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
