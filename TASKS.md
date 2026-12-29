# Epics

Board in Jira/Trello style. Rules:

- A card is an epic: one large finished part of the project with everything about it inside. Not a list of small tasks.
- It fits into one session. One session takes one epic, from the start to the end. Too big for that: make two epics.
- P1 blocks version 1.0, P2 should be in it, P3 can wait. The first card that waits for nobody is the next one.
- A new idea goes into the epic it belongs to. Every session updates and improves the epics.
- **Delete an epic when it is done**, history is in `CHANGELOG.md`.
- New ids go on from the last number. Last used: **AKT-68**.

## For version 1.0

### AKT-59 · P1 · The site runs in Cloudflare Workers, on a computer

**Goal.** The same site works in a Python Worker with `pywrangler dev`. The site on waitress and all tests keep working. Why Workers: `MEMORY.md`, 2026-12-28. What the trial showed: `deploy.md`, section Workers.

**To do**

- Folder `worker/`: entry file with one Durable Object, `wrangler.jsonc`, its own `pyproject.toml` with Python 3.14 and Flask only.
- `db.py` works with a file as now and with the SQL API of the Durable Object: rows by name and by number, `lastrowid`, `rowcount`, `:name` values. The version of the schema lives in a table. `transactionSync` takes a function, so `with db.transaction()` needs another form.
- Password: `scrypt` from `node:crypto`, the same hashes as now. There is no command line there, so the first password comes from a secret of the Worker.
- Styles, script, fonts and pictures as static assets, with a year of cache for `fonts/` only. `sign.jpg` and `yeranos.jpg` lie in that folder on the owner's computer and must not be uploaded.
- `secret_key` as a secret, `AKTIVUP_*` as variables. Templates, `*.json` and `schema.sql` stay in the Worker.

**Done when**

- All public pages, `/admin` and `/events` open with `pywrangler dev` in three languages.
- A booking is still there after a restart, two people cannot take one seat.
- Tests pass on the system Python and on 3.14.

### AKT-60 · P1 · Photos and care of data in the Worker

**Goal.** Everything that uses the disk or a timer today works in Cloudflare. After AKT-59.

**To do**

- Photos in R2, made smaller by the Images binding instead of Pillow: a photo of 12 megapixels took 202 MB there and the limit is 128. As now: no EXIF, at most 300 KB.
- Smaller copies for phones (`srcset`).
- Daily `store.forget_old()` by an alarm. Counters of `limits.py` survive when the object falls asleep.
- Backup: Cloudflare can return the database to any moment of the last 30 days. A command for it, and the text `copies` under the booking form says 30 days.

**Done when**

- A photo can be added, shown, made first and deleted, and a deleted one is gone from R2.
- A name is erased on time without visitors. Ten wrong passwords close the login also after a sleep.
- The database was really returned to an earlier moment once.

### AKT-61 · P1 · Release on aktivuphiking.com

**Goal.** The site is open for everyone, empty, and the club starts to fill it. After AKT-60.

**Waits for** the owner: plan Workers Paid, 5 USD a month, if the measurement shows that the free plan is not enough. Probably yes: a page takes 13 to 17 ms on a computer, a password check 54, the free plan gives 10.

**To do**

- First launch on a temporary `workers.dev` address in demo mode, without real requests of people. Measure the cold start and the CPU time.
- Connect the domain: certificate Active, `www` leads to the main address, decide about Request Body Buffering.
- A new empty database, nothing from the trial moves there. `AKTIVUP_DEMO=0`. The club gets its password.
- Send a link to a trip and to a post in WhatsApp and look at the card.
- Delete what is not needed any more: `deploy/`, waitress, `flask backup` and `restore`, `drop_samples()` in `db.py`, sections Server and Cloudflare in `deploy.md`.

**Done when**

- `scripts/check_live.py https://aktivuphiking.com` says OK from two computers.
- The club signed in and added the first trip.

### AKT-62 · P1 · Answers of the club on the site

**Goal.** Nothing on the site is a guess of ours.

**Waits for** the club. Do not invent the answers. The first three questions were given to the owner on 2026-12-29.

**To do**

- The block "The peaks of 2027" on the page Trips. Keep: a place on the picture in the trip form. Not needed: delete the block, `peaks.svg`, `peak_x`, `peak_y` and the texts.
- Trips without a photo: a simple drawing by type of trip, as now, or no picture.
- People on photos agree to be published. The club uploads the photos, so it asks them.
- Original logo, SVG or a large PNG: then also `icon.svg` and `share.png`.
- Packing lists for each type of trip, now in `trip.html`.
- Payment text for the reply message: bank, Idram or cash. Admin, Settings.
- How many days after a trip names and phones are kept. Admin, Settings.

**Done when** every line above has an answer and the site shows it.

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
