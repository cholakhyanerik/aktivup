# Epics

Board in Jira/Trello style. Rules:

- A card is an epic: one large finished part of the project with everything about it inside. Not a list of small tasks.
- It fits into one session. One session takes one epic, from the start to the end. Too big for that: make two epics.
- P1 blocks version 1.0, P2 should be in it, P3 can wait. The first card that waits for nobody is the next one.
- A new idea goes into the epic it belongs to. Every session updates and improves the epics.
- **Delete an epic when it is done**, history is in `CHANGELOG.md`.
- New ids go on from the last number. Last used: **AKT-70**.

## Now

### AKT-61 · P1 · The club starts to use the site

**Goal.** The site is open since 1.0.0 (2026-12-30), empty. The club signs in, adds the first trip and gets its letters.

**Waits for** the club and the owner:

- The club has its password and a short instruction since 2026-12-30.
- The address for letters came on 2026-12-31 and was added in Cloudflare the same day (the account is on the free plan, there letters go only to verified addresses). The club presses the link in the letter of Cloudflare, then writes the same address in Settings. An agent can look whether it is verified, see `deploy.md`.
- The logo as a file: header, `icon.svg`, `share.png`. Nothing waits for it.

**To do**

- The trial letter and one about a real request came, not into Spam.
- Send a link to a trip and to a post in WhatsApp and look at the card.
- `scripts/check_live.py https://aktivuphiking.com` from a second computer.
- Search: the site is confirmed in Google, Bing and Yandex. The sitemap was sent to all three on 2026-12-31. Google showed "Couldn't fetch", but Googlebot took the file in the same minute with 200 (statistics of Cloudflare): look again in a few days. After a week look in all three for errors of pages.
- After a week look at the statistics of the Worker in Cloudflare. Outcomes `exceededCpu` or error 1102 mean: tell the owner that Workers Paid (5 USD a month) is needed. After it a new deploy, the limit is written into a version at the upload.

**Done when**

- The club signed in and added the first trip.
- A letter about a request came to the club.

### AKT-69 · P2 · Only one way to run the site

**Goal.** The spare way with a server is gone, the project is much smaller. **Waits for** AKT-61: the spare way stays until the club has used the site for a week.

**To do**

- Delete `deploy/`, waitress, `flask backup` and `restore`, `flask set-password`, `ProxyFix`, `upgrade_trips()`, `hide_secrets()` and `drop_samples()` in `db.py`, the version in `PRAGMA user_version`, the old place of the data `instance/` (`data_dir()`, `.gitignore`, the guard hook, `.claude/settings.json`), their tests, sections Server and Cloudflare in `deploy.md`, the server part of `README.md`.
- Decide how the site is started for development: `flask run` with a password from `.env`, or only the local Worker.
- `scripts/check_live.py`: the part for a server (`--limits` from the server itself).

**Done when** all pages work in the local Worker and in development, and nothing in the project speaks about a server.

## After 1.0

### AKT-65 · P3 · Trips from season to season

**Goal.** The work put into a trip is used again. **To do:** page of past trips with photos, copy a finished trip with new dates in the admin area, reminder text one day before (weather, meeting point, packing list). **Done when** a trip is repeated in under a minute and visitors see past trips.

### AKT-66 · P3 · More voices on the site

**Goal.** Members take part, the club keeps control. **To do:** several photos in one post, reviews after a trip, optional approval of reviews, events and news before they appear. **Done when** nothing of a visitor is public without the club, and a helper needs no approval unless the club turned it on.

### AKT-67 · P3 · Every language has its own address

**Goal.** Search and links in chats show Russian and English too, now they see only Armenian. **To do:** `/ru/hikes` and `/en/hikes`, `hreflang`, all three in `sitemap.xml`, previews in the language of the link, own descriptions for hikes, booking, news and gallery (now all four repeat the one of the home page). **Done when** old addresses still work and each language is found.

### AKT-68 · P3 · Card payment

**Goal.** A seat can be paid on the site. **Waits for** a merchant contract of the club with a bank. **To do:** payment page of the bank, status "paid" set by the bank, refund on cancellation. **Done when** a real payment and a refund went through.
