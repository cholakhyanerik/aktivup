# Tasks

Board in Jira/Trello style. Rules:

- One task is one small result, S is under an hour, M is half a day. Bigger tasks get split.
- P1 blocks version 1.0, P2 should be in it, P3 can wait.
- Move a card to "In progress" when you start. **Delete it when it is done**, history is in `CHANGELOG.md`.
- New ids go on from the last number. Last used: **AKT-48**.

## In progress

Nothing.

## To do for 1.0

### Security

- [ ] **AKT-7** · P2 · S · Keep the helper id and a mark of the code in the session instead of the code itself.
- [ ] **AKT-39** · P2 · S · Store only a hash of the booking `token`, like helper codes: then a leaked copy does not open or cancel requests. Old links must still work.

### Hosting

Decision of 2026-12-28: no server, the site moves into Cloudflare Workers, see `MEMORY.md`. The site on this computer and all tests keep working at every step.

- [ ] **AKT-40** · P1 · S · Trial: the home page opens with `pywrangler dev`, Flask inside one Durable Object with its SQLite. Write down the Python version there (ours is newer), whether the password check works, the size, the start time and the CPU time. If something is impossible, stop and choose again.
- [ ] **AKT-41** · P1 · M · `db.py` works with the SQL API of the Durable Object and with a file as now. No `BEGIN` and no `PRAGMA user_version` there: transactions through the storage API, the version in a table. Two people still cannot take one seat.
- [ ] **AKT-42** · P1 · S · Photos in R2, shrunk by the Images binding instead of Pillow. The result still has no EXIF.
- [ ] **AKT-43** · P1 · S · Styles, scripts and pictures as static assets, `secret_key` as a secret of the Worker, `AKTIVUP_*` as variables.
- [ ] **AKT-44** · P1 · S · Daily `store.forget_old()` by an alarm. Counters of `limits.py` survive when the object falls asleep.
- [ ] **AKT-45** · P1 · S · Backup: Cloudflare can return the database to any moment of the last 30 days. A command for it, a check that it works, and the text `copies` under the booking form says 30 days.
- [ ] **AKT-46** · P1 · S · First launch on a temporary `workers.dev` address in demo mode, `scripts/check_live.py` says OK.
- [ ] **AKT-47** · P2 · S · After the move delete what is not needed: `deploy/`, waitress, `flask backup` and `restore`, sections Server and Cloudflare Tunnel.

### Launch

- [ ] **AKT-48** · P1 · S · The club approved the site: `AKTIVUP_DEMO=0` when the site is on its domain and the real seats and prices (AKT-27) are in.

### Pages

- [ ] **AKT-16** · P1 · S · Open Graph tags: a trip link in WhatsApp shows its photo, name and dates.
- [ ] **AKT-17** · P1 · S · Friendly page for errors 405 and 500 in three languages.
- [ ] **AKT-18** · P2 · S · Host the fonts on the site instead of Google Fonts: faster and more private. Then remove both Google addresses from `CSP` in `__init__.py`.
- [ ] **AKT-19** · P2 · S · Smaller copies of photos for phones (`srcset`).
- [ ] **AKT-20** · P2 · S · Keyboard and screen reader check of the booking path.
- [ ] **AKT-21** · P2 · S · `robots.txt` and `sitemap.xml`, closed in demo mode.

### Admin

- [ ] **AKT-22** · P2 · M · Tell the club about a new booking even if the visitor did not press "send" (email or Telegram).
- [ ] **AKT-23** · P2 · S · Show the last login of each helper.
- [ ] **AKT-24** · P2 · S · Participant list of a trip for printing.

## Waiting for the owner

Only the owner can buy, all of it in Cloudflare.

- [ ] **AKT-13** · P1 · S · Plan Workers Paid, 5 USD a month. Not before AKT-46 shows that it is needed.
- [ ] **AKT-14** · P1 · S · Domain `.com`. Then connect it to the Worker, "Always Use HTTPS", the rate limiting rule and the options from section Cloudflare of `deploy.md`. Done when: `scripts/check_live.py` says OK from two computers.

## Waiting for the club

The club decides these. Prepare everything around them, do not invent the answers.

- [ ] **AKT-26** · P1 · S · Original logo file (SVG or a large PNG).
- [ ] **AKT-27** · P1 · S · Real seat numbers, prices, heights and packing lists.
- [ ] **AKT-28** · P1 · S · Permission to publish photos with people. Then bring back `sign.jpg` and `yeranos.jpg` (on the owner's computer, listed in `.gitignore`): `seed.json`, the home page, its caption `cCap`.
- [ ] **AKT-29** · P1 · S · Payment text for the reply message (bank, IDram or cash).
- [ ] **AKT-38** · P1 · S · How many days after a trip names and phones are kept. Then enter the number in Admin → Settings.

## After 1.0

- [ ] **AKT-30** · P3 · S · Optional approval of helper events before they appear.
- [ ] **AKT-31** · P3 · S · Export bookings to CSV.
- [ ] **AKT-32** · P3 · M · Language in the address (`/ru/hikes`), so search engines see all three.
- [ ] **AKT-33** · P3 · M · Page of past trips with photos.
- [ ] **AKT-34** · P3 · S · Copy a finished trip with new dates in the admin area.
- [ ] **AKT-35** · P3 · M · Reminder text one day before the trip: weather, meeting point, packing list.
- [ ] **AKT-36** · P3 · M · Reviews after a trip, shown after the club approves them.
- [ ] **AKT-37** · P3 · M · Card payment, only after the club has a merchant contract.
