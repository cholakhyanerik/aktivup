# Shared memory

One memory for Claude, Gemini and any other agent. Facts and decisions that the code does not show.
One line per fact, newest decision on top of its section. Correct old lines, do not pile up new ones.
Never write here: names of people, phone numbers, passwords, keys, booking data.

## Owner

- Works on Windows, switches between Claude and Gemini on the same project.
- Writes in Russian. Answer in Russian, briefly. Project documents stay in English.
- Has a Microsoft Store developer account with one published app.
- Buys only at Cloudflare. Does not want a server of another company and does not want the site to run on his computer.
- Prefers to pay for a year at once where it is possible. The Cloudflare docs show Workers Paid only by the month (checked on 2026-12-28), look at the payment page again before buying. The yearly Pro and Business plans of a domain are something else and are not needed.
- Many repositories share his free GitHub Actions minutes.

## Product

- The club approved the site (the owner said so on 2026-12-28). It is open since 2026-12-30, demo mode is off. The club puts its photos on the site itself, so it also decides about people on them.
- Bookings go through WhatsApp or Instagram, that is how the club already talks to people.
- The owner asked for these pages: home, trips with calendar buttons, booking, gallery. Then a separate simple page for people who only add events (`/events`). On 2026-12-29 the club asked for a news blog, filled in the same simple way.
- Colours come from the logo of the club: black, lime, white.
- The release starts empty: no trips, photos or news. The club signs in to `/admin` at once and adds everything itself (its decision of 2026-12-29).

## Decisions

- 2026-12-31: the owner asked that after every update the site itself shows in a small window what was added and changed, in the language of the visitor. Chosen without asking: it opens once and only for those who were here before, a newcomer has nothing to compare with. Later it is a button in the footer: the header in Armenian has no place left. The mark is a cookie of the server, not `localStorage`: Safari deletes that after 7 days, and hikers come back less often.
- 2026-12-31: the owner asked for one font (Google Sans, its licence allows it) and live motion in 1.1.0, the design itself must not change. Chosen without asking: `ccmp` is off on every page, not only in Armenian, because the club writes the meeting point once for all languages. What is on the screen when a page opens is not hidden and does not appear again. The one exception is the picture of peaks: with one or two trips it is on the first screen, and it is the main moment. The photo of a post grows only between its card and the post, between the home page and the news it flew apart from its card.
- 2026-12-31: chosen without asking: every page for visitors has one own `<style>` with a one-time key, the permission for the transition between pages. Chrome missed the same line in `site.css` in 1 or 2 pages of 16, with the key 0 of 192. The policy still allows nothing without the key.
- 2026-12-31: measured in Chrome on a slow network with a slow processor: the biggest thing on the home page is painted after 0.75 s on a phone (before 0.71) and 0.79 s on a computer (before 0.74). The price is the script: the first paint waits for it, so nothing jumps on any page (CLS 0), before some pages moved a little.
- 2026-12-31: the owner added the site to Google Search Console, Bing Webmaster Tools and Yandex Webmaster. For Yandex an agent added a `TXT` record to the domain. Agents cannot sign in there: the owner presses the buttons and sends the sitemap.
- 2026-12-31: the owner allowed the deploy of 1.1.0 and later of 1.2.0, both are on the site since that day. Every deploy needs a new permission, as before: each one was allowed by its number, and only it.
- 2026-12-30: measured on the free plan with trial copies, now deleted: a page 0.1 to 0.2 s, 6 to 8 ms of CPU, the login and photos up to 400 ms, ten photos at once 3.7 s. About 3800 requests, none was stopped, although the documentation gives 10 ms. So Workers Paid is not bought. The owner asked to be told when it is needed.
- 2026-12-30: chosen without asking: the spare way with a server is deleted a week after the release, not with it (AKT-69). If something is wrong with the Worker, there is somewhere to go.
- 2026-12-30: the owner sent the club its first password, the file with it is deleted. Nobody can read it from the site: lost means a new one. The secret key is nowhere outside Cloudflare: a new one only signs people out.
- 2026-12-30: chosen without asking: the club learns about requests by email, not by Telegram. The domain is already in Cloudflare, so there is no bot, no token and no new account, and everyone has a mailbox. Names and phones are not in the letters: the site promises to erase them, and a mailbox does not. Letters also tell about cancellations, a free seat is news too.
- 2026-12-30: letters work only in Cloudflare. On a computer the setting is not shown: that way of running goes away in AKT-69, SMTP for it would be thrown away with it.
- 2026-12-30: the CSV has semicolons in Armenian and Russian and commas in English, that is what Excel expects in these languages. Google Sheets understands both.
- 2026-12-30: chosen without asking: the token of a private link is not random any more, it is counted from the booking code with the key of the site. So the site can show "Your requests" without keeping a link anywhere. The database keeps its hash, so links also outlive a new key. The price: whoever has both the database and the key can count the links, also after the key was changed. And if a deleted booking and a new one ever get the same code (1 in 28 million), they get the same link.
- 2026-12-30: helper codes stay 12 letters, longer ones are hard to type. With a plain SHA-256 rented video cards would find one from a leaked database in days, so the database keeps `scrypt` of it, counted only at the login.
- 2026-12-30: measured with random data: `secure_delete` alone left a token in 21 of 868 updated databases and a phone in 9 of 2757 after single deletions, `VACUUM` left none. After the daily deletion of names there was nothing left in 3200 databases, so it has no `VACUUM`.
- 2026-12-30: a stolen cookie still works in another browser, as on any site, only nothing can be read out of it. A helper is helped by a new code, everyone at once by a new `AKTIVUP_SECRET_KEY`.
- 2026-12-30: the owner turned R2 on. It is a subscription without a monthly price, 10 GB are free.
- 2026-12-30: photos stay in R2 as planned, not in the database of the Durable Object, although that would be simpler (one place, returned in time together with the rest): every photo would then wait in the one queue of the site.
- 2026-12-30: chosen without asking: a small copy of 960 px for phones, one size is enough. The return in time is a command for the owner of the account, not a button in `/admin`: it erases every request made since then. The counters against spam moved into the database on a computer too, to have one way instead of two.
- 2026-12-30: a trial Worker without a public address was in the account for a short time, then deleted. The owner allowed that one command, a deploy needs a permission every time. The return of the database and Images work for real, R2 is still to be tried (AKT-61).
- 2026-12-30: the site runs in a local Worker. Chosen without asking: the password of the club is a secret with its hash, never the password itself, and it is set again at every start. Workers Logs are off because of private links. The address `workers.dev` is off until the release. The check of the Worker runs only on a computer, not on GitHub, to save minutes.
- 2026-12-30: Cloudflare recommends its new program `cf` instead of `wrangler`. We stay with `wrangler`: `pywrangler`, the tool for Python, is built on it.
- 2026-12-29: more answers of the club. Logo: something for now, the file comes later. To bring: water, a little food, spare, warm and loose clothes; the club writes such a list for every trip, so there is a field for more things. The passport for trips abroad was added by us. Payment: cash or bank transfer, and **bank details are never written on the site**. Names and phones: 2 days after the trip.
- 2026-12-29: answers of the club. Peaks: the club adds them itself, so the picture is drawn from the trips that have the mark in the form. A trip without a photo keeps the drawing by its type, the club changes it when needed. People on the photos agree to be published, the club takes care of that.
- 2026-12-29: the owner wants epics on the board, not small tasks: one epic is one session, finished completely. Old card numbers up to AKT-58 are only in git.
- 2026-12-29: photos are saved at most 300 KB. The documentation of Meta allows 600 KB for a preview in WhatsApp, several other sources saw only 300 work. A real message was not sent yet, that is in AKT-61.
- 2026-12-29: "no pictures" in the release includes the two photos of the home page. They were fixed in the template and the club could not change them, so now they are the first two of the gallery. Contacts of the club stay in a new database: without them the buttons do not work. Drawings by type of trip stay for trips without a photo. The owner asked to delete the old samples from the database on his computer too: version 0.14.0 does it at its first start, except samples with requests or changes. Agents may not open `instance/`, the permissions forbid it.
- 2026-12-29: news live on the helper page `/events`, with the same code: the club already knows it. Every helper can write news, and a post appears at once, like an event. The club did not say who may write or show an example, so this was chosen by analogy.
- 2026-12-29: the domain is `aktivuphiking.com`, the club chose the name and the owner bought it in Cloudflare. Paid until 2027-12-29, renews by itself, 11.17 USD a year, the owner's data is hidden in WHOIS.
- 2026-12-29: the trial worked on a computer: Flask in a Durable Object with its SQLite shows the pages, takes a booking and keeps it after a restart. So the plan of 2026-12-28 stays. Workers have Python 3.14 and ours is 3.15: the Worker has its own `pyproject.toml`, the site keeps the system version.
- 2026-12-28: the site moves into Cloudflare Workers, no server. Cloudflare sells no ordinary server with a disk, and the owner buys nothing elsewhere. Flask runs in Python Workers, one Durable Object keeps SQLite and is one process like now, photos go to R2. Expected price: 5 USD a month (Workers Paid), the free plan gives 10 ms of CPU per request and one page alone takes more. The server files in `deploy/` stay as a spare way until the move works.
- 2026-12-28: the Cloudflare account is connected to Claude as the connector `claude.ai Cloudflare` (`mcp.cloudflare.com`). The connectors `Cloudflare Developer Platform` and `plugin:cloudflare` are not signed in, do not use them. A session sees a connector only if it was added before the session started.
- 2026-12-28: the tunnel is managed in Cloudflare, not by a file on the server: an agent with access to the account changes it through the API, the server needs only a token. Without an account it was checked with a quick tunnel (`trycloudflare.com`) from a temporary branch on GitHub. A new address must not be asked before it is in DNS: the refusal is remembered for minutes.
- 2026-12-28: the server is Ubuntu or Debian with systemd, without Docker: one process and one folder with data do not need it. The restart check is a systemd timer with curl, not code inside the app: it also works when the whole process hangs.
- 2026-12-28: there is no Linux on the owner's computer. Changes in `deploy/` were checked on GitHub: a temporary branch with its own `ci.yml`, started by `gh workflow run ci.yml --ref <branch>`, then deleted. It ran the steps of `deploy.md`, then killed, froze and stopped the site. A real reboot was not tested, only that the units are enabled.
- 2026-12-28: `flask restore` brings back everything as on the day of the copy, also the old password and helper codes, and says so before it asks. Keeping some new values would give a mix nobody can predict. One exception is `keep_days`: the current period of the site stays, because it works for all requests, old ones too. The current data is always saved first, because a wrong zip is an easy mistake.
- 2026-12-28: a backup zip has no `secret_key` and is not encrypted. With the key anyone who finds the copy could enter `/admin`; without it the copy still has names and phones, and before 0.19.0 also the links of visitors to their requests. The standard library cannot write encrypted zips, so keep copies in a private place.
- 2026-12-28: requests stay without a name after the deletion of names and phones, because seats and payments are counted from them. It cannot be undone.
- 2026-12-28: `Strict-Transport-Security` lasts one year, without `includeSubDomains` and `preload`: the domain may get other sites.
- 2026-12-27: the GitHub repository is public, the owner decided so. Everything in git is visible to everyone, this file too.
- 2026-12-27: photos where a face can be recognised stay out of git: a public history cannot be taken back. The club uploads its photos in `/admin`, they are not in git.
- 2026-12-27: `uv audit` reports GHSA-rr9w-vmjp-9cg9 in Pillow 13.0.0, there is no fixed version. The site does not use `ImageMath`, so it is not affected. Update Pillow when a fix appears.
- 2026-12-26: the three main files are full copies, not links or imports. Symbolic links break on Windows, and rule 17 forbids `@import`.
- 2026-12-26: Claude auto memory is off in this project (`autoMemoryEnabled: false`), otherwise Claude and Gemini would remember different things.
- 2026-12-26, replaced on 2026-12-28: hosting plan was a small server with a disk behind Cloudflare Tunnel.
- 2026-12-26: events of helpers appear on the site at once, without approval. The club can hide or close them.
- 2026-12-26: no card payments. They need a merchant contract of the club with a bank.
- 2026-12-26: SQLite and one process are enough for one club. No ORM, no queue, no separate frontend.
