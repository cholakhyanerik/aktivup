# Changelog

Newest first. Versions follow [Semantic Versioning](https://semver.org).

## 1.4.1 - 2027-01-01

Only about running the site on a computer. Nothing changes for visitors and for the club in Cloudflare.

### Changed

- The database, photos and the secret key are kept in `.aktivup` in the home folder, not in `instance/` inside the project: from there names and phones would get into the private copy on Google Drive. A database in an old `instance/` still opens while the new folder has none.
- `uv run aktivup` and `flask set-password` say where the data is. `AKTIVUP_DATA` understands `~`.
- README has a section "Clean computer": programs with versions, commands in order, how to check that everything works. A test compares its versions with the project.
- For agents: rule 20, the project starts on a clean computer by this section. The hook protects the new data folder too.

### Fixed

- README advised `uv self update`, which does not work when uv came from winget or pip.

## 1.4.0 - 2026-12-31

### Changed

- Admin → About the club: a text changed in one language must be changed in the other two as well, otherwise nothing is saved and the site shows where. For a typo there is a tick, it appears only after this answer.
- The small text is there in all three languages or in none.

## 1.3.0 - 2026-12-31

### Added

- Admin → About the club: the club changes the part of the home page about itself. The title, the main text and the small text in three languages, and the photo next to them.
- This photo is separate from the gallery. Without it the second photo of the gallery stays there, as before.

### Changed

- When the club has its own photo there, Admin → Photos no longer offers "Make second": that place is taken.

### Fixed

- News: the tick "Remove the photo" stays after an error in the text. Before, the photo quietly remained.

## 1.2.0 - 2026-12-31

### Added

- "What is new on the site": after an update a small window opens by itself, once, in the language of the visitor, and tells what was added, changed and fixed. Later a button at the bottom of every page opens it, also without JavaScript.
- It does not disturb: a person who is here for the first time does not see it, during a booking, in Admin and on the page of helpers it waits for another page.
- The site remembers in a cookie which update a person has seen. Nothing else is in it.

## 1.1.0 - 2026-12-31

**The site is alive: mountains grow, the trail is laid, flags land in their places. The design is the same**

### Added

- The picture of peaks: mountains grow by dates, the line of the ridge runs over them, flags land on the summits, heights count up.
- Home: lines of the heading rise one by one, the photo slowly moves away. "How to join": the trail goes from flag to flag, every flag brings its step.
- Pages change softly: the header stands still, the lime line of the menu moves to the new item, the photo of a news card grows into the photo of the post.
- Trips and news rise when the scroll reaches them. In the gallery the pressed photo grows into the big place. Seats and the sum roll on − and +. The lime card of a request slides in, "Copy" answers clearly.
- Buttons spring, the burger turns into a cross, the phone menu, calendars and language blocks open smoothly.
- Admin and the page of helpers do not make anyone wait: only buttons, "Saved" and a short highlight of the changed request.
- Who asked the phone or computer for less motion sees a calm and complete site. The same without JavaScript and on paper.

### Changed

- One font for everything, also the logo and the picture for links: Google Sans, with Armenian, Russian and Latin letters. 87 KB instead of 173.

### Fixed

- A long word in the meeting point made the page of a trip scroll sideways on a phone.
- The meeting point takes the whole row on a phone, its long Armenian words are not cut any more.
- The menu of a phone lying on its side did not fit on the screen and did not scroll.
- Texts do not move any more while a page opens on a slow network.
- After "Back" the booking form showed the chosen seats with the sum for one.

## 1.0.0 - 2026-12-30

**The site is open: https://aktivuphiking.com**

### Added

- The site runs in Cloudflare, without a server: empty, in three languages, with https. `www` leads to the main address.
- The database lives in Eastern Europe, the nearest place to Yerevan that Cloudflare offers.

### Changed

- The line "sample site" is gone, search engines may see the site.
- A link to the site in a chat is signed with the words of the home page, not with "Home".
- The version of `wrangler` is fixed in `worker/package.json`.
- For agents: files that git ignores have a private copy outside the repository, compared at the start of a session and saved at its end (`CLAUDE.md`).

## 0.20.0 - 2026-12-30

### Added

- The club gets an email about every new request and every cancellation, also when the visitor did not press "send". The address is set in Admin → Settings, a trial letter comes at once. No name and no phone number is in a letter, only the hike, the seats and a link to the request. Letters go out only in Cloudflare.
- A letter that did not go out is sent again with the next request or within an hour, and Admin says so.
- List of participants of a hike: to call from a phone, to print on one page with a box to tick, or as a table (CSV) for Excel.
- Photos get smaller in the browser before they are sent: three photos of 9 MB are now 4 MB together. The place where a photo was taken stays in the phone. Without JavaScript everything works as before.
- The limits stand next to every field for photos: 30 photos at once, and without JavaScript also the size in MB.
- Admin → Photos says which two photos are on the home page, and any other photo can be made the second.
- Admin → Helpers shows the day of the last sign-in.

### Changed

- A long caption on a small tile of the gallery takes one line.

### Fixed

- An old page of the club, open while a visitor cancelled, brought the cancelled request back. Now the club is told that the request has changed.
- A second press while photos are being sent no longer adds them twice.
- The form of a hike could not be sent without a Russian and an English name, although only the Armenian one is needed.

## 0.19.0 - 2026-12-30

### Security

- A copy of the database opens nobody's request: it keeps only a fingerprint of the private link of a visitor. Old links and old codes of helpers work as before, the database updates itself at the first start.
- Codes of helpers cannot be guessed from a copy of the database: their fingerprints are now as slow to try as the password.
- New cookies have no code of a helper and no links of a visitor inside. Helpers sign in with their code once more after the update. A cookie of an older version is cleaned by the next login or booking.
- **Delete backup zips made before this version** when the update is checked: they still have working links inside.

### Fixed

- The phone number of a deleted request could stay in an empty part of the database file. It leaves the file now, also from databases of older versions, and never gets into a backup.

### Changed

- "Your requests" on the booking page needs one question to the database instead of up to twenty. In a browser that already has requests the list starts anew, their links still work.

## 0.18.1 - 2026-12-30

### Changed

- Tried in the real Cloudflare: the database went back to an earlier moment and forward again, photos from phones, also HEIC, come out upright, light and without hidden notes.
- A heavy photo is sent to Cloudflare Images in full only once, the next steps use the smaller result.

## 0.18.0 - 2026-12-30

### Added

- Photos work in the Cloudflare Worker: the club and helpers add, change and delete them there like on a computer. A photo loses the place where it was taken and every other hidden note.
- Phones get a smaller copy of every new photo, so the gallery and the news open faster. Photos added before keep working as they are.
- In Cloudflare old names and phones are deleted every night, also when nobody opens the site.
- `scripts/return_database.py` returns the database in Cloudflare to any moment of the last 30 days and can undo it.

### Changed

- The text under the booking form says that the backup keeps a name for 30 more days.
- Ten wrong passwords in 15 minutes close the login, now also when the site was restarted in between. The database keeps a fingerprint of the address of the visitor for this, not the address.
- A form that is too big gets a page that says how much is allowed and leads back to the form.
- A stranger with a whole IPv6 network of a hosting company gets a limit of tries too.

### Fixed

- In the Worker an answer to a big form could break off in the middle.
- The text under a photo no longer jumps while the photo loads, and the menu no longer flashes on a phone.

## 0.17.0 - 2026-12-30

### Added

- The whole site runs in a Cloudflare Worker, on a computer for now: all pages in three languages, booking, `/admin` and `/events`. Nothing is published yet, and photos cannot be added there until the next step.
- `scripts/check_worker.py` starts this Worker and uses it like people do: two people want the last seat, the club signs in, a restart keeps the requests.

### Fixed

- A form of a few megabytes made of empty fields could take all the memory of the site. It is refused now.

### Changed

- The version of the database is kept in a table. Databases of older versions update themselves at the first start, old backup zips can still be restored.

## 0.16.0 - 2026-12-29

### Added

- What to bring: the list of the club on every trip (water, a little food, spare, warm and loose clothes, a passport for trips abroad). The club and helpers add their own things for one trip, one per line.
- Payment: visitors and the reply of the club say "in cash or by bank transfer". Bank details are not on the site, the club sends them in a message. The words can be changed in the settings.

### Changed

- Names and phone numbers are deleted two days after the trip. For a trip without a date the days are counted from one week after the request, otherwise a phone number would be gone before the hike. The club can set another number, now from 1 day, or leave the field empty to delete nothing.

### Fixed

- A busy database or a read-only disk no longer stops the pages on the day when names have to be deleted. The site tries again with the next request.
- The date of a trip that people have booked cannot be removed, only changed: otherwise their phone numbers would be deleted before the hike.
- A backup also works when the database is read-only, and has no names whose time is over.

## 0.15.0 - 2026-12-29

### Added

- The club puts a trip on the picture of peaks itself: a mark in the trip form, with a date and a height. The mountain appears in the order of dates and at its real height next to the others, for any number of trips.

### Changed

- The heading of the picture names the years of its trips by itself.

### Fixed

- A long Armenian date no longer covers the name of the trip in the list.

### Removed

- The drawn picture with six fixed mountains, and the short names that only the old samples had.

## 0.14.0 - 2026-12-29

### Added

- A link to a trip or a post in a chat shows its photo, name, dates and price. Without an own photo it shows the logo.
- Home page: the three latest news posts. Without posts there is no block. The first two steps of "How to join us" are links.
- Friendly pages in three languages for a broken site and for an address that works only as a button.
- `robots.txt` and `sitemap.xml` for search engines, closed in demo mode.
- Keyboard and screen reader: a link to skip the menu, names for the buttons minus and plus, the new number of seats is spoken, after a mistake the wrong field is chosen at once.

### Changed

- Fonts come from the site itself, not from Google: faster, and Google does not learn who visits.
- New photos are at most 300 KB: quick on a phone, and chats show them next to a link.
- The sample trips and photos of versions before 0.13.0 disappear at the next start. A sample that was changed or booked stays, with a drawing by its type.
- `TASKS.md` is a board of epics, one epic is one session.

### Fixed

- Choosing a trip or a status with the arrow keys no longer reloads the page at every step. The page changes when the person leaves the list.
- After a change of a request the admin page stays at this request, not at the top.
- A field with a mistake has a red border.
- A trip over New Year shows both years.
- A small file with a huge picture inside no longer takes a gigabyte of memory: more than 60 megapixels are refused.
- Private links of visitors no longer get into the log when a page breaks, on any server.
- An element chosen with Tab no longer hides under the bar with WhatsApp and Instagram on a phone.

## 0.13.0 - 2026-12-29

### Changed

- A new site is empty: no trips, photos or news. The club adds everything in the admin area. A database that already has data keeps it.
- The home page takes its pictures from the gallery: the first photo is on top, the second is next to the text about the club. Without photos the page is complete too.
- The dark layer under the title of the home page is stronger: the text is readable on any photo, also on snow.

### Added

- Pages without trips or photos say so and lead to WhatsApp and Instagram, in three languages. The admin area shows where to start.

### Fixed

- On a short page the footer stays at the bottom of the window.
- Trips: no link to a calendar file when there is not a single date to put into it.
- `scripts/check_live.py` no longer reports a wrong cookie when the site has no trips.

### Removed

- `seed.json` with the sample trips.

## 0.12.0 - 2026-12-29

### Added

- News: page `/news` with a date, a photo and a text for each post, newest first. Links in the text can be pressed.
- Helpers add news on the same page and with the same code as events. A post appears at once, a helper edits and deletes only their own.
- Club: tab News in the admin area, all posts can be edited, hidden and deleted.
- A post is written in one, two or all three languages. Without a translation visitors see the language that is there.

### Changed

- The page of a helper is called "My page" and has two lists, events and news. The club sees how many of each a helper has.
- Helpers and the club no longer see the WhatsApp and Instagram buttons in the header, those are for visitors. The links stay in the footer.

### Fixed

- The photo of a deleted event, or one replaced by another photo, no longer stays on the server.
- A comment hidden inside an uploaded photo is no longer published.
- Two people who edit one event at the same moment no longer leave it without its photo.
- A long description with many line breaks no longer loses its last letters.
- Armenian menu: the items no longer overlap for people who are signed in. "Sign out" fits on a phone, small links are easier to press.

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
