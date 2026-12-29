# Tasks

Board in Jira/Trello style. Rules:

- One task is one small result, S is under an hour, M is half a day. Bigger tasks get split.
- P1 blocks version 1.0, P2 should be in it, P3 can wait.
- Move a card to "In progress" when you start. **Delete it when it is done**, history is in `CHANGELOG.md`.
- New ids go on from the last number. Last used: **AKT-58**.

## In progress

Nothing.

## To do for 1.0

### Security

- [ ] **AKT-7** · P2 · S · Keep the helper id and a mark of the code in the session instead of the code itself.
- [ ] **AKT-39** · P2 · S · Store only a hash of the booking `token`, like helper codes: then a leaked copy does not open or cancel requests. Old links must still work.

### Hosting

Decision of 2026-12-28: no server, the site moves into Cloudflare Workers, see `MEMORY.md`. The site on this computer and all tests keep working at every step.
The trial of 2026-12-29 worked: pages, booking and saved data. What was learned is in `deploy.md`, section Workers.

- [ ] **AKT-50** · P1 · S · Folder `worker/`: entry file with one Durable Object, `wrangler.jsonc`, its own `pyproject.toml` with Python 3.14 and Flask only. The site itself stays on the system Python. The home page opens with `pywrangler dev`, the tests also pass on 3.14.
- [ ] **AKT-41** · P1 · M · `db.py` works with the SQL API of the Durable Object and with a file as now: rows by name and by number, `lastrowid`, `rowcount`, `:name` values. The version of the schema lives in a table. `transactionSync` takes a function, so `with db.transaction()` needs another form. Two people still cannot take one seat.
- [ ] **AKT-49** · P1 · S · Password in the Worker: `scrypt` from `node:crypto`, the same hashes as now. There is no command line there, so the first password comes another way, for example as a secret of the Worker.
- [ ] **AKT-42** · P1 · S · Photos in R2, shrunk by the Images binding instead of Pillow. The result still has no EXIF. Pillow starts there, but a photo of 12 megapixels took 202 MB of memory and the limit is 128.
- [ ] **AKT-43** · P1 · S · Styles, scripts and pictures as static assets, `secret_key` as a secret of the Worker, `AKTIVUP_*` as variables. Templates, `*.json` and `schema.sql` stay in the Worker.
- [ ] **AKT-44** · P1 · S · Daily `store.forget_old()` by an alarm. Counters of `limits.py` survive when the object falls asleep.
- [ ] **AKT-45** · P1 · S · Backup: Cloudflare can return the database to any moment of the last 30 days. A command for it, a check that it works, and the text `copies` under the booking form says 30 days.
- [ ] **AKT-46** · P1 · S · First launch on a temporary `workers.dev` address in demo mode, `scripts/check_live.py` says OK. Measure there what a computer cannot show: the cold start and the CPU time.
- [ ] **AKT-47** · P2 · S · After the move delete what is not needed: `deploy/`, waitress, `flask backup` and `restore`, sections Server and Cloudflare Tunnel.

### Launch

- [ ] **AKT-51** · P1 · S · Connect `aktivuphiking.com` to the Worker, after AKT-46. Before that: the certificate is Active, `www` leads to the main address, decide if Request Body Buffering is needed without waitress. Done when: `scripts/check_live.py` says OK from two computers.
- [ ] **AKT-48** · P1 · S · Release: `AKTIVUP_DEMO=0` when the site is on its domain. The database is new and empty, nothing from the trial address (AKT-46) moves there. The club gets its password and starts in `/admin`.

### Pages

- [ ] **AKT-16** · P1 · S · Open Graph tags: a link to a trip or a news post in WhatsApp shows its photo, name and dates.
- [ ] **AKT-17** · P1 · S · Friendly page for errors 405 and 500 in three languages.
- [ ] **AKT-18** · P2 · S · Host the fonts on the site instead of Google Fonts: faster and more private. Then remove both Google addresses from `CSP` in `__init__.py`.
- [ ] **AKT-19** · P2 · S · Smaller copies of photos for phones (`srcset`).
- [ ] **AKT-20** · P2 · S · Keyboard and screen reader check of the booking path.
- [ ] **AKT-21** · P2 · S · `robots.txt` and `sitemap.xml`, closed in demo mode.
- [ ] **AKT-52** · P2 · S · Home page: the three latest news posts. No posts: no block.
- [ ] **AKT-58** · P3 · S · Home page: the step "Choose a trip" is a link to `/hikes`, now a page without a next trip has no link to the list. On `/hikes` without trips: buttons WhatsApp and Instagram under the text.

### Admin

- [ ] **AKT-22** · P2 · M · Tell the club about a new booking even if the visitor did not press "send" (email or Telegram).
- [ ] **AKT-57** · P2 · S · Photos: the first two cards say where they stand on the home page, the others get a button "Make second". Then the help text gets shorter.
- [ ] **AKT-23** · P2 · S · Show the last login of each helper.
- [ ] **AKT-24** · P2 · S · Participant list of a trip for printing.

## Waiting for the owner

Only the owner can buy, all of it in Cloudflare.

- [ ] **AKT-13** · P1 · S · Plan Workers Paid, 5 USD a month. Not before AKT-46 shows that it is needed. Probably yes: on a computer a page takes 13 to 17 ms and a password check 54, the free plan gives 10.

## Waiting for the club

The club decides these. Prepare everything around them, do not invent the answers.

- [ ] **AKT-26** · P1 · S · Original logo file (SVG or a large PNG).
- [ ] **AKT-27** · P1 · S · Check of the packing lists, they are in `trip.html` for each type of trip. Seats, prices and heights the club enters itself.
- [ ] **AKT-29** · P1 · S · Payment text for the reply message (bank, IDram or cash).
- [ ] **AKT-38** · P1 · S · How many days after a trip names and phones are kept. Then enter the number in Admin → Settings.
- [ ] **AKT-53** · P2 · S · First trips, photos and news, added by the club in `/admin` right after the release. Until then the pages say that there is nothing yet.

## After 1.0

- [ ] **AKT-30** · P3 · S · Optional approval of helper events and news before they appear.
- [ ] **AKT-31** · P3 · S · Export bookings to CSV.
- [ ] **AKT-32** · P3 · M · Language in the address (`/ru/hikes`), so search engines see all three.
- [ ] **AKT-33** · P3 · M · Page of past trips with photos.
- [ ] **AKT-34** · P3 · S · Copy a finished trip with new dates in the admin area.
- [ ] **AKT-35** · P3 · M · Reminder text one day before the trip: weather, meeting point, packing list.
- [ ] **AKT-36** · P3 · M · Reviews after a trip, shown after the club approves them.
- [ ] **AKT-54** · P3 · S · Several photos in one news post.
- [ ] **AKT-55** · P3 · S · The picture with peaks on the page Trips is shown only for trips with `peak_x`, and new trips never get it. Ask the club: a place on the picture in the trip form, or delete the block.
- [ ] **AKT-56** · P3 · S · When no database with the old sample trips is in use: delete `lake.jpg`, `sunset.jpg` and the `trip-*.svg` that `forms.KINDS` does not name.
- [ ] **AKT-37** · P3 · M · Card payment, only after the club has a merchant contract.
