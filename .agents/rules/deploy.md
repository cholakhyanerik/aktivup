---
description: "Hosting on Cloudflare, GitHub Actions minutes, versions"
trigger: glob
globs: "deploy/**, worker/**, scripts/check_live.py, scripts/check_worker.py, scripts/return_database.py, src/aktivup/_headers, src/aktivup/.assetsignore, .github/**, pyproject.toml, .python-version, .env.example, src/aktivup/cli.py"
---
# Deploy

**Hosting**

- The data folder needs a permanent disk. The disk of Cloudflare Containers is erased when the container sleeps, so SQLite and uploads cannot live there.
- **The site is in Cloudflare Workers since 2026-12-30**, see section Workers. The owner buys only at Cloudflare. Sections Server and Cloudflare below are the spare way until AKT-69.
- One Durable Object with SQLite, not D1: its SQL is synchronous and it is one process, like the site now. D1 has neither, `store.py` would have to change. Photos go to R2.
- `AKTIVUP_PROXY=1` behind Cloudflare. The app trusts exactly one proxy: the tunnel must talk to waitress directly, without nginx or Caddy between them, or the spam limits will see one address for everyone.
- waitress removes `X-Forwarded-*` by default, `cli.py` turns that off and `ProxyFix` decides whom to trust. The test client skips waitress: check proxy changes through `cli.main()`, as `test_server_passes_what_the_proxy_says` does.
- With `AKTIVUP_PROXY=1` keep `AKTIVUP_HOST=127.0.0.1`: whoever reaches waitress past the tunnel can forge an address and go around the limits.
- The site takes its address from `Host`. Do not set another `httpHostHeader` in the tunnel, `X-Forwarded-Host` is ignored.
- `AKTIVUP_PROXY=1` belongs to a domain where https works for good: browsers that saw `Strict-Transport-Security` refuse plain http for a year. The app sends it only over https. HSTS in the Cloudflare panel stays off.
- Keep Rocket Loader and Web Analytics off in Cloudflare: they add scripts to the pages, and `CSP` blocks them.
- `/healthz`: on the server ask `http://127.0.0.1:8000/healthz` (the app), from outside `https://<domain>/healthz` (the app and the tunnel). 503 means the database, no answer means the app or the tunnel. Allow 5 seconds for the answer: a locked database is an error after one.
- A check every few minutes also runs the daily `store.forget_old()` on days without visitors.
- One process.

**Workers**

The site https://aktivuphiking.com, folder `worker/`.

```sh
uv run python scripts/check_worker.py      check everything in a local Worker, less than a minute, needs Node.js
uv run --directory worker pywrangler dev   the site on http://localhost:8787, first copy .dev.vars.example to .dev.vars
uv run --directory worker pywrangler deploy     update the real site: only with the permission of the owner, after all checks and the commit
uv run python scripts/check_live.py https://aktivuphiking.com     after every deploy
```

- The version of `wrangler` is in `worker/package.json`, `npm ci` in `worker/` installs it. Raise it together with the other dependencies.
- PowerShell of a new Windows refuses `npm` and `npx`, scripts are forbidden there. `npm.cmd`, `npx.cmd` and `uv run --directory worker pywrangler <command>` work.
- Secrets stay when the site is updated. A new password of the club: `npx wrangler secret put AKTIVUP_PASSWORD_HASH` in `worker/`, the hash as in `.dev.vars.example`. Then check the address for letters in Settings.
- A brand-new Worker is unknown to some servers of Cloudflare for half a minute: they answer 404 with "error code: 1042", also after others have answered 200. A form sent then is lost. Wait two minutes before the first use.
- The database is in Eastern Europe (`locationHint="eeur"` in `entry.py`), the first call decided that. It cannot be moved.
- The free plan gives 10 ms of CPU per request, more only now and then. If visitors see error 1102, the site needs Workers Paid and a new deploy.
- Rate limit of the domain: 40 requests in 10 seconds from one address. Scripts that check the real site must be slow, otherwise they get 429.
- `www` is a proxied record `AAAA 100::` and a redirect rule of the domain. The record of the main address is made by the deploy.
- Two `TXT` records of the domain, `google-site-verification` and `yandex-verification`, prove to Google Search Console and Yandex Webmaster who owns the site. They look unused, never delete them: the owner loses the access there.
- Cloudflare put its Web Analytics into the pages by itself, although `settings/rum` of the domain said `off`. After writing `off` once more the script was gone in two minutes. `check_live.py` sees it.
- Trying something in the real Cloudflare also needs a permission: another `name`, another bucket and `workers_dev: true` in a copy of `wrangler.jsonc`, then delete all of it. Never try on the real site.

- `worker/entry.py`: every request goes to one Durable Object `aktivup`, which holds Flask and the database. `create_app()` runs in its `__init__`. Everything else is the usual code from `src/aktivup/`, taken by `base_dir`.
- `worker/` is its own uv project: Workers have Python 3.14.2 (`compatibility_date` 2026-12-22) and only Flask, no Pillow and no waitress. `pylock.toml` is written by `pywrangler`, keep both lock files in git.
- `.py` files are uploaded by themselves, `*.html`, `*.json`, `*.sql` and `*.mjs` only because of `rules` in `wrangler.jsonc`. A new type of file needs a new rule there. Warnings about duplicate modules are harmless.
- Files from `static/` are given out by Cloudflare without Flask: their headers are in `src/aktivup/_headers`, and `src/aktivup/.assetsignore` decides what is published. A photo in `.gitignore` must be there too, a test compares them.
- Secrets: `AKTIVUP_SECRET_KEY` and `AKTIVUP_PASSWORD_HASH`. The password of the club is what the second one says at every start, `flask set-password` does not exist there. Change the secret to change the password. A value that is not a hash closes `/admin` for everyone. A new `AKTIVUP_SECRET_KEY` signs everyone out and empties "Your requests", but private links of visitors still work, also for a thief who has the old key together with the database.
- `.dev.vars` is read as it is. In a file for `--env-file` wrangler replaces `$name` with a variable, so `$` needs a backslash.
- The form is read before Flask starts. While Python code runs, no other request can come in between. `run_sync` breaks this: never use it inside the site. Only an `await` lets others in, so between Flask and `settle()` there is none.
- Photos: `entry.py` takes the form apart, `bucket.Photos.accept` makes each photo smaller with Images and puts it into R2, Flask gets the name of the file instead of the photo. After the answer `settle()` deletes what is not needed. `Default` gives `/uploads/` out of R2 itself, without the Durable Object.
- The form with photos is taken apart by JavaScript, not by werkzeug: the memory of Python grows for one big photo and never gets smaller.
- A form without photos may have 64 KB (`MAX_FORM`), with photos 25 MB and 30 files (`MAX_UPLOAD`, `images.MAX_PHOTOS`) and only from someone signed in, more is 413. All photos at once 32 MB (`MAX_READING`), the next one waits. Forms of visitors are not in that sum: otherwise 512 connections that announce a form and send nothing would close the booking for everyone. Every form has a time limit.
- A form that is refused is still read to the end and thrown away (`skip`), at most 15 seconds. An answer before that breaks the connection, and the person sees an error of the browser instead of the page.
- `/uploads/` and `/static/` never reach the Durable Object, also when there is no such file: the rate limiting rule does not count them, and there is one queue for the whole site.
- Images takes a photo up to 20 MB, 5000 photos a month are free (then error 9422, the club sees "not a picture"). It keeps the copyright from EXIF and cannot be told not to, so `bucket.clean` removes the rest. The local Images ignores `quality`: photos there come out smaller in pixels. Tried with the real one on 2026-12-30: it turns a photo by its EXIF, takes HEIC and WebP, refuses SVG, the result is a progressive JPEG.
- Letters go out after the answer of Flask: `send.mjs` calls the binding `EMAIL` of Cloudflare Email Service. From Python it is not possible: `send` of a JavaScript object is taken by the protocol of generators there. The sender `AKTIVUP_SENDER` must be in `allowed_sender_addresses` and its domain turned on in Email Service.
- To a verified address letters are free on every plan. To any other address only Workers Paid can send, 3000 a month are included.
- A new address for letters: `POST /accounts/{account_id}/email/routing/addresses` through the Cloudflare connector, `GET` shows `verified`. Cloudflare writes to it, only the owner of the mailbox can press the link. Never write the address into git.
- The local Cloudflare sends nothing: it writes the subject into the log and the text into a file, `scripts/check_worker.py` reads both.
- `ctx.waitUntil` of a Durable Object does not take a coroutine, although the documentation says so: use `Site.later`.
- `alarm()` runs every night at 00:05 in Yerevan: erases old names, deletes leftover photos, sends letters that wait. An error or a letter that did not go out means one more try in an hour. The alarm lives in the database and survives a restart.
- An object without visitors falls asleep after 70 to 140 seconds and loses its memory: whatever must survive goes into the database.
- `hashlib.scrypt` does not exist there, `entry.py` adds it from `node:crypto`, the hashes are the same. Python cannot take a `Buffer` from JavaScript: return a string.
- `/tmp` is memory and is lost at every start. All memory is 128 MB, more restarts the site.
- The address of a visitor is `CF-Connecting-IP`, taken from the request itself. In the WSGI `environ` a header `CF_Connecting_IP` of the visitor would be mixed into it. `X-Forwarded-*` come from the visitor unchanged, `entry.py` deletes them.
- Workers Logs stay off: they keep the address of every page, also `/request/<token>`. `wrangler tail` shows errors live.
- `Keeper` in `entry.py` is a second entrance, only for this account: `scripts/return_database.py` calls it through a remote service binding. Never give it a route.
- Trial in the real Cloudflare on 2026-12-30, free plan, from the computer of the owner through a tunnel: a page 90 to 110 ms, the login 500 to 760 ms, a form of 25 MB did not restart the site. The first Worker takes 3 ms of CPU per request (P99 24), the start 1.6 s.
- Size 2.4 MB, the limit is 64. The first request after a start takes 3 s on a computer, a page about 15 ms, a password check 54 ms. Cloudflare makes a snapshot of the memory, there the start should be faster.

**The database of an earlier moment**

Cloudflare keeps every change of the database for 30 days. This is the backup, nothing has to be started for it.

```sh
uv run python scripts/return_database.py "2026-12-29 18:00"   Yerevan time, needs the wrangler login of the owner
```

- Everything written later is lost: requests, trips, news. Helper codes become the old ones, the password of the club stays the current one (it comes from the secret).
- The command prints a bookmark. The same command with it undoes the return: write it down before anything else.
- Photos are in R2, not in the database. Those deleted since then do not come back, their places stay empty until the club adds them again. Those added since then stay in R2 and still open by their address, but the club does not see them: when the return is final, compare the list of the bucket with `store.FILES` and delete the rest.
- Names whose time is over come back too and are erased with the first request. The 30 days of the history start again for them: do not return the database without need.
- A helper code that was closed since then works again. Close it at once.
- The restart breaks what the site is doing at that moment, one request may fail.
- A new database has no history for the first minutes: the command answers "This database has no history", then it works.
- It does not work in the local Worker: there is no history there. In the real Cloudflare a return and its undo were done on 2026-12-30, both took a few seconds and the next pages opened at once.
- `cf durable-objects export --bookmark` downloads the database of an earlier moment and changes nothing: look there first if only one record is needed.

**Server**

Ubuntu 24.04, Debian 13 or newer. The code is in `/opt/aktivup`, the data in `/var/lib/aktivup`, settings in `/opt/aktivup/.env`. Install, as root:

```sh
apt-get install -y curl git sudo
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh
useradd --system --home-dir /var/lib/aktivup --shell /usr/sbin/nologin aktivup
git clone https://github.com/cholakhyanerik/aktivup /opt/aktivup
cd /opt/aktivup
cp .env.example .env
UV_PYTHON_INSTALL_DIR=/opt/python uv sync --locked --no-dev --compile-bytecode
systemctl link /opt/aktivup/deploy/aktivup-health.service
systemctl enable --now /opt/aktivup/deploy/aktivup.service /opt/aktivup/deploy/aktivup-health.timer
```

Commands (`set-password`, `backup`, `restore`) run as the user of the site. As root they leave files the site cannot write. After the installation run `set-password` first:

```sh
cd /opt/aktivup && sudo -u aktivup AKTIVUP_DATA=/var/lib/aktivup .venv/bin/flask --app aktivup backup
```

Update, after a backup:

```sh
cd /opt/aktivup && git pull --ff-only &&
UV_PYTHON_INSTALL_DIR=/opt/python uv sync --locked --no-dev --compile-bytecode &&
systemctl daemon-reload && systemctl restart aktivup
```

- The site starts after a reboot and 5 seconds after a crash. Every minute `aktivup-health.timer` asks `/healthz`: no answer three times in a row means a restart, a hung site is back in one or two minutes. 503 is an answer, a restart does not repair a database.
- Nobody outside may be able to cause a restart. That is why waitress accepts 500 connections: cloudflared alone keeps up to 100 open.
- `/opt/aktivup` belongs to root, never `chown` it to `aktivup`: root runs the units from there and puts values from `.env` into a shell command. Secrets in `.env` need `chmod 600`.
- `systemctl stop aktivup` keeps the site stopped, the timer does not start it again. Do this before `restore`, then `systemctl start aktivup`.
- Always give `UV_PYTHON_INSTALL_DIR`. Otherwise uv puts Python into `/root`, where the service cannot read it.
- The units are links into `/opt/aktivup/deploy`, so `git pull` updates them.
- The log: `journalctl -u aktivup -u aktivup-health`. Change `.env`, then `systemctl restart aktivup`.

**Cloudflare**

The tunnel is managed in Cloudflare (dashboard or API), the server has only its token. **The address is opened last:** before that a password would travel without https, and all visitors would share one limit.

The domain is `aktivuphiking.com`. Done there on 2026-12-29 through the API: steps 2, 3, 6 and 7. They are settings of the domain and stay useful with the Worker. Not done: 4, 5 and everything about the tunnel.

1. The domain is in Cloudflare and its Universal certificate is Active. A new domain waits from 15 minutes to 24 hours.
2. SSL/TLS, Edge Certificates: "Always Use HTTPS" on, HSTS off.
3. Rate limiting rule (the free plan has one, 10 seconds): `not starts_with(http.request.uri.path, "/static/") and not starts_with(http.request.uri.path, "/uploads/")`, 40 requests in 10 seconds from one IP, block for 10 seconds.
4. Configuration rule for all requests: Request Body Buffering "Full". Otherwise about 500 unfinished requests fill waitress, and the health check restarts the site.
5. `www`: a proxied DNS record `AAAA www 100::` and a redirect rule, wildcard `https://www.*` to `https://${1}`, 301, keep the query string.
6. Off, because they change pages or add scripts: Rocket Loader, Web Analytics, Bot Fight Mode, Email Address Obfuscation (on by default).
7. "Remove visitor IP headers" and "Pseudo IPv4" stay off: the limits need the real address.
8. On the server `AKTIVUP_PROXY=1` in `/opt/aktivup/.env` and `systemctl restart aktivup`.
9. A tunnel `aktivup` without routes, its token on the server, see below.
10. The last step opens the site: published application `<domain>` to `http://127.0.0.1:8000`. Leave every other option of the route empty.

Install the tunnel after the Server section, as root:

```sh
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' > /etc/apt/sources.list.d/cloudflared.list
apt-get update && apt-get install -y cloudflared
```

Paste the token of the tunnel, press Enter and Ctrl+D. The last command fails if the tunnel does not connect:

```sh
(umask 077; cat > /etc/aktivup-tunnel.token)
systemctl enable --now /opt/aktivup/deploy/aktivup-tunnel.service
```

Then check the site from outside, all lines must be OK on both computers:

- On the server: `cd /opt/aktivup && .venv/bin/python scripts/check_live.py https://<domain> --limits`. Never `uv run` there: it installs the development packages into the live site.
- On another computer within 15 minutes, without a restart in between: `uv run python scripts/check_live.py https://<domain>`.
- Once on the real domain: hold 505 POST requests with an unfinished body, `/healthz` must still answer. A quick tunnel cannot show this, it allows 200 requests.

Later:

- Never use `cloudflared service install <token>`: the token stays in the command line, every user of the server sees it.
- The token leaked: a thief can serve a false copy of the site. "Rotate token" with "Also disconnect existing replicas" (API: rotate, then `DELETE .../cfd_tunnel/<id>/connections`), a new token file, `systemctl restart aktivup-tunnel`. Then a new club password and new helper codes.
- Update: `apt-get update && apt-get install -y --only-upgrade cloudflared && systemctl restart aktivup-tunnel`.
- A photo deleted by the club leaves Cloudflare within an hour (`s-maxage`). Faster: Purge Cache, Custom Purge, its address.
- `LogFilterPatterns` in both units keeps private links `/request/<token>` out of the journal. It needs systemd 253: Ubuntu 24.04 or Debian 13, not older.

**GitHub Actions**

- One workflow, one job, about a minute, 5 minutes at most.
- It runs for pull requests and pushes to `main`, and only when code, tests, dependencies or agent files change.
- A new push cancels the running check. No schedules, no matrix, no macOS or Windows runners (they cost more minutes).
- Actions are pinned to a commit hash.

**Versions**

- Semantic versioning in `pyproject.toml`. The first entry of `CHANGELOG.md` has the same number, a test checks it. Run `uv lock` after the change.
- Minimum versions in `pyproject.toml` are the versions the tests ran with.
