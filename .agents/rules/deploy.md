---
description: "Hosting on Cloudflare, GitHub Actions minutes, versions"
trigger: glob
globs: "deploy/**, worker/**, scripts/check_live.py, scripts/check_worker.py, src/aktivup/_headers, src/aktivup/.assetsignore, .github/**, pyproject.toml, .python-version, .env.example, src/aktivup/cli.py"
---
# Deploy

**Hosting**

- `instance/` needs a permanent disk. The disk of Cloudflare Containers is erased when the container sleeps, so SQLite and uploads cannot live there.
- **Plan since 2026-12-28: Cloudflare Workers without a server**, see section Workers. Left: epics AKT-60 and AKT-61. The owner buys only at Cloudflare. Sections Server and Cloudflare below are the spare way, ready and checked, until the move works.
- One Durable Object with SQLite, not D1: its SQL is synchronous and it is one process, like the site now. D1 has neither, `store.py` would have to change. Photos go to R2.
- `AKTIVUP_PROXY=1` behind Cloudflare. The app trusts exactly one proxy: the tunnel must talk to waitress directly, without nginx or Caddy between them, or the spam limits will see one address for everyone.
- waitress removes `X-Forwarded-*` by default, `cli.py` turns that off and `ProxyFix` decides whom to trust. The test client skips waitress: check proxy changes through `cli.main()`, as `test_server_passes_what_the_proxy_says` does.
- With `AKTIVUP_PROXY=1` keep `AKTIVUP_HOST=127.0.0.1`: whoever reaches waitress past the tunnel can forge an address and go around the limits.
- The site takes its address from `Host`. Do not set another `httpHostHeader` in the tunnel, `X-Forwarded-Host` is ignored.
- `AKTIVUP_PROXY=1` belongs to a domain where https works for good: browsers that saw `Strict-Transport-Security` refuse plain http for a year. The app sends it only over https. HSTS in the Cloudflare panel stays off.
- Keep Rocket Loader and Web Analytics off in Cloudflare: they add scripts to the pages, and `CSP` blocks them.
- `/healthz`: on the server ask `http://127.0.0.1:8000/healthz` (the app), from outside `https://<domain>/healthz` (the app and the tunnel). 503 means the database, no answer means the app or the tunnel. Allow 5 seconds for the answer: a locked database is an error after one.
- A check every few minutes also runs the daily `store.forget_old()` on days without visitors.
- One process only. `AKTIVUP_DEMO=0` only after the club agrees.

**Workers**

The site in Cloudflare, folder `worker/`. It works on a computer since 0.17.0, nothing is published yet (AKT-61).

```sh
uv run python scripts/check_worker.py      check everything in a local Worker, half a minute, needs Node.js
uv run --directory worker pywrangler dev   the site on http://localhost:8787, first copy .dev.vars.example to .dev.vars
```

- `worker/entry.py`: every request goes to one Durable Object `aktivup`, which holds Flask and the database. `create_app()` runs in its `__init__`. Everything else is the usual code from `src/aktivup/`, taken by `base_dir`.
- `worker/` is its own uv project: Workers have Python 3.14.2 (`compatibility_date` 2026-12-22) and only Flask, no Pillow and no waitress. `pylock.toml` is written by `pywrangler`, keep both lock files in git.
- `.py` files are uploaded by themselves, `*.html`, `*.json`, `*.sql` and `*.mjs` only because of `rules` in `wrangler.jsonc`. A new type of file needs a new rule there. Warnings about duplicate modules are harmless.
- Files from `static/` are given out by Cloudflare without Flask: their headers are in `src/aktivup/_headers`, and `src/aktivup/.assetsignore` decides what is published. A photo in `.gitignore` must be there too, a test compares them.
- Secrets: `AKTIVUP_SECRET_KEY` and `AKTIVUP_PASSWORD_HASH`. The password of the club is what the second one says at every start, `flask set-password` does not exist there. Change the secret to change the password. A value that is not a hash closes `/admin` for everyone.
- `.dev.vars` is read as it is. In a file for `--env-file` wrangler replaces `$name` with a variable, so `$` needs a backslash.
- The form is read before Flask starts. While Python code runs, no other request can come in between. `run_sync` breaks this: never use it inside the site.
- `hashlib.scrypt` does not exist there, `entry.py` adds it from `node:crypto`, the hashes are the same. Python cannot take a `Buffer` from JavaScript: return a string.
- `/tmp` is memory and is lost at every start. All memory is 128 MB, more restarts the site and clears the counters of `limits.py`. That is why a form may have 1 MB (`MAX_BODY`).
- The address of a visitor is `CF-Connecting-IP`, taken from the request itself. In the WSGI `environ` a header `CF_Connecting_IP` of the visitor would be mixed into it. `X-Forwarded-*` come from the visitor unchanged, `entry.py` deletes them.
- Workers Logs stay off: they keep the address of every page, also `/request/<token>`. `wrangler tail` shows errors live.
- Size 2.4 MB, the limit is 64. The first request after a start takes 3 s on a computer, a page about 15 ms, a password check 54 ms. Cloudflare makes a snapshot of the memory, there the start should be faster.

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
- A restart clears the counters of `limits.py`, so nobody outside may be able to cause one. That is why waitress accepts 500 connections: cloudflared alone keeps up to 100 open.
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
