# Tasks

Board in Jira/Trello style. Rules:

- One task is one small result, S is under an hour, M is half a day. Bigger tasks get split.
- P1 blocks version 1.0, P2 should be in it, P3 can wait.
- Move a card to "In progress" when you start. **Delete it when it is done**, history is in `CHANGELOG.md`.
- New ids go on from the last number. Last used: **AKT-37**.

## In progress

Nothing.

## To do for 1.0

### Repository

- [ ] **AKT-2** · P1 · S · Run the tests and the site on Windows. Done when: `uv run pytest` passes and the agent hooks start there.

### Security

- [ ] **AKT-3** · P1 · S · Send `Content-Security-Policy`: own files and Google Fonts only. Done when: every page works and a test checks the header.
- [ ] **AKT-4** · P1 · S · Send `Strict-Transport-Security` when `AKTIVUP_PROXY=1`.
- [ ] **AKT-5** · P1 · S · Short privacy note under the booking form: what is stored, why, for how long. Three languages.
- [ ] **AKT-6** · P1 · M · Delete names and phones some time after the trip. Done when: the club sets the number of days in settings and old bookings lose personal data.
- [ ] **AKT-7** · P2 · S · Keep the helper id and a mark of the code in the session instead of the code itself.
- [ ] **AKT-8** · P2 · S · Do not trust `X-Forwarded-Host` from visitors: it is used for the link in the helper message.

### Hosting

- [ ] **AKT-9** · P1 · S · Command `flask backup`: a safe copy of the database (SQLite backup API) and uploads into one zip.
- [ ] **AKT-10** · P1 · S · Command that restores such a zip, with a test: backup, restore, same bookings.
- [ ] **AKT-11** · P1 · S · Page `/healthz` that checks the database, for the server and the tunnel.
- [ ] **AKT-12** · P1 · S · Start the app as a service after a reboot. Done when: the steps are in the `deploy.md` rules.
- [ ] **AKT-13** · P1 · S · Cloudflare Tunnel to the app, `AKTIVUP_PROXY=1`. Done when: the log shows different visitor addresses, not one.
- [ ] **AKT-14** · P1 · S · Connect the domain, turn on "Always use HTTPS".
- [ ] **AKT-15** · P2 · S · Daily automatic backup to R2, keep the last 14.

### Pages

- [ ] **AKT-16** · P1 · S · Open Graph tags: a trip link in WhatsApp shows its photo, name and dates.
- [ ] **AKT-17** · P1 · S · Friendly page for errors 405 and 500 in three languages.
- [ ] **AKT-18** · P2 · S · Host the fonts on the site instead of Google Fonts: faster and more private.
- [ ] **AKT-19** · P2 · S · Smaller copies of photos for phones (`srcset`).
- [ ] **AKT-20** · P2 · S · Keyboard and screen reader check of the booking path.
- [ ] **AKT-21** · P2 · S · `robots.txt` and `sitemap.xml`, closed in demo mode.

### Admin

- [ ] **AKT-22** · P2 · M · Tell the club about a new booking even if the visitor did not press "send" (email or Telegram).
- [ ] **AKT-23** · P2 · S · Show the last login of each helper.
- [ ] **AKT-24** · P2 · S · Participant list of a trip for printing.

## Waiting for the club

The club decides these. Prepare everything around them, do not invent the answers.

- [ ] **AKT-25** · P1 · S · Approval of the site. Then `AKTIVUP_DEMO=0`.
- [ ] **AKT-26** · P1 · S · Original logo file (SVG or a large PNG).
- [ ] **AKT-27** · P1 · S · Real seat numbers, prices, heights and packing lists.
- [ ] **AKT-28** · P1 · S · Permission to publish photos with people. Then bring back `sign.jpg` and `yeranos.jpg` (on the owner's computer, listed in `.gitignore`): `seed.json`, the home page, its caption `cCap`.
- [ ] **AKT-29** · P1 · S · Payment text for the reply message (bank, IDram or cash).

## After 1.0

- [ ] **AKT-30** · P3 · S · Optional approval of helper events before they appear.
- [ ] **AKT-31** · P3 · S · Export bookings to CSV.
- [ ] **AKT-32** · P3 · M · Language in the address (`/ru/hikes`), so search engines see all three.
- [ ] **AKT-33** · P3 · M · Page of past trips with photos.
- [ ] **AKT-34** · P3 · S · Copy a finished trip with new dates in the admin area.
- [ ] **AKT-35** · P3 · M · Reminder text one day before the trip: weather, meeting point, packing list.
- [ ] **AKT-36** · P3 · M · Reviews after a trip, shown after the club approves them.
- [ ] **AKT-37** · P3 · M · Card payment, only after the club has a merchant contract.
