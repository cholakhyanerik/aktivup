# Epics

Board in Jira/Trello style. Rules:

- A card is an epic: one large finished part of the project with everything about it inside. Not a list of small tasks.
- It fits into one session. One session takes one epic, from the start to the end. Too big for that: make two epics.
- P1 blocks version 1.0, P2 should be in it, P3 can wait. The first card that waits for nobody is the next one.
- A new idea goes into the epic it belongs to. Every session updates and improves the epics.
- **Delete an epic when it is done**, history is in `CHANGELOG.md`.
- New ids go on from the last number. Last used: **AKT-68**.

## For version 1.0

### AKT-60 · P1 · One trial in the real Cloudflare

**Goal.** What the Worker on a computer cannot show is tried once in the real Cloudflare. The code is finished since 0.18.0 and checked by `scripts/check_worker.py`.

**Waits for** the permission to put a temporary Worker into the account of the owner. Without a public address and with invented data, deleted right after the trial. The free plan is enough.

**To do**

- Deploy a copy of the site as `aktivup-trial`: another `name`, no `r2_buckets` (R2 is not turned on yet, a dictionary in memory instead), `workers_dev` off, random secrets. Reach it through a remote service binding, like `scripts/return_database.py` does.
- `return_to(target, "aktivup-trial")`: add a trip, return to the moment before it, undo.
- Images: a photo with EXIF of a phone held upright, a photo of 20 MB, HEIC. Size at most 300 KB, upright, nothing hidden inside.
- Memory: a form of 25 MB does not restart the object. CPU time of a page, of a password check and of the first start, for AKT-61.
- Delete the Worker, correct `deploy.md`.

**Done when** the database was really returned to an earlier moment and back, and the numbers are in `deploy.md`.

### AKT-61 · P1 · Release on aktivuphiking.com

**Goal.** The site is open for everyone, empty, and the club starts to fill it. After AKT-60.

**Waits for** the owner, both in one visit to the Cloudflare dashboard:

- R2 turned on (Storage & databases, R2, Overview). It is a subscription without a monthly price: 10 GB are free, the photos of the club take less than 1.
- Plan Workers Paid, 5 USD a month, if the measurement shows that the free plan is not enough. Probably yes: a page takes 13 to 17 ms on a computer, a password check 54, the free plan gives 10. It also stops the site after 100,000 written rows a day.

**To do**

- Create the bucket `aktivup-photos`, without a public address.
- First launch on a temporary `workers.dev` address (`workers_dev` in `wrangler.jsonc`, off now) in demo mode, without real requests of people. Measure the cold start and the CPU time.
- Before the first launch choose the place of the Durable Object: a `locationHint` for Yerevan. It cannot be changed later.
- `pywrangler` runs the newest `wrangler` from npm with the login of the owner: fix its version in `worker/package.json` with a lock file, for `scripts/return_database.py` too.
- Secrets: a new `AKTIVUP_SECRET_KEY` and `AKTIVUP_PASSWORD_HASH`. Decide how errors are seen: Workers Logs are off, because they keep private links.
- Connect the domain: certificate Active, `www` leads to the main address, decide about Request Body Buffering.
- A new empty database, nothing from the trial moves there. `AKTIVUP_DEMO=0`. The club gets its password.
- Send a link to a trip and to a post in WhatsApp and look at the card.
- The logo as a file, if the club has sent it by then: header, `icon.svg`, `share.png`. The release does not wait for it, the name in letters stays until then.
- Delete what is not needed any more: `deploy/`, waitress, `flask backup` and `restore`, `upgrade_trips()` and `drop_samples()` in `db.py`, sections Server and Cloudflare in `deploy.md`. With them the version in `PRAGMA user_version`.

**Done when**

- `scripts/check_live.py https://aktivuphiking.com` says OK from two computers.
- The club signed in and added the first trip.

### AKT-63 · P2 · A leaked copy of the data opens nothing

**Goal.** Whoever gets the database or a cookie cannot act as a visitor or a helper.

**To do**

- The session of a helper keeps the id and a mark of the code instead of the code itself. A new code ends old sessions, as now.
- The database keeps only a hash of the booking `token`, like helper codes. Old links still work, old databases are converted once.

**Done when**

- A test finds neither tokens nor codes in the database file and in the cookie.
- Links to requests made before the change open and cancel.

### AKT-64 · P2 · Admin area for everyday work

**Goal.** The club manages trips from a phone without asking anyone.

**To do**

- A new booking reaches the club even if the visitor did not press "send": email or Telegram.
- Participant list of a trip for printing and as CSV.
- Photos get smaller in the browser before they are sent (canvas, about 2000 px): fast from a phone in the mountains, and many photos fit into one form. Without JavaScript everything stays as now.
- The limit in MB stands next to the field for photos. On small tiles of the gallery a long caption takes one line.
- Photos: the first two cards say where they stand on the home page, the others get a button "Make second". Then the help text gets shorter.
- Last login of each helper.

**Done when** a booking made without "send" is noticed, and the list for a trip fits on one printed page.

## After 1.0

### AKT-65 · P3 · Trips from season to season

**Goal.** The work put into a trip is used again. **To do:** page of past trips with photos, copy a finished trip with new dates in the admin area, reminder text one day before (weather, meeting point, packing list). **Done when** a trip is repeated in under a minute and visitors see past trips.

### AKT-66 · P3 · More voices on the site

**Goal.** Members take part, the club keeps control. **To do:** several photos in one post, reviews after a trip, optional approval of reviews, events and news before they appear. **Done when** nothing of a visitor is public without the club, and a helper needs no approval unless the club turned it on.

### AKT-67 · P3 · Every language has its own address

**Goal.** Search and links in chats show Russian and English too, now they see only Armenian. **To do:** `/ru/hikes` and `/en/hikes`, `hreflang`, all three in `sitemap.xml`, previews in the language of the link. **Done when** old addresses still work and each language is found.

### AKT-68 · P3 · Card payment

**Goal.** A seat can be paid on the site. **Waits for** a merchant contract of the club with a bank. **To do:** payment page of the bank, status "paid" set by the bank, refund on cancellation. **Done when** a real payment and a refund went through.
