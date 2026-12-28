---
description: "Hosting on Cloudflare, GitHub Actions minutes, versions"
trigger: glob
globs: ".github/**, pyproject.toml, .python-version, .env.example, src/aktivup/cli.py"
---
# Deploy

**Hosting**

- `instance/` needs a permanent disk. The disk of Cloudflare Containers is erased when the container sleeps, so SQLite and uploads cannot live there.
- Default plan: a small server with a disk, Cloudflare Tunnel in front of it, the domain in Cloudflare. HTTPS is automatic and no port is open.
- Cloudflare only: bookings move to D1 or a Durable Object and photos to R2. It is a big change of `db.py` and `images.py`, decide it as a separate task.
- `AKTIVUP_PROXY=1` behind Cloudflare. The app trusts exactly one proxy: the tunnel must talk to waitress directly, without nginx or Caddy between them, or the spam limits will see one address for everyone.
- Keep Rocket Loader and Web Analytics off in Cloudflare: they add scripts to the pages, and `CSP` blocks them.
- One process only. `AKTIVUP_DEMO=0` only after the club agrees.

**GitHub Actions**

- One workflow, one job, about a minute, 5 minutes at most.
- It runs for pull requests and pushes to `main`, and only when code, tests, dependencies or agent files change.
- A new push cancels the running check. No schedules, no matrix, no macOS or Windows runners (they cost more minutes).
- Actions are pinned to a commit hash.

**Versions**

- Semantic versioning in `pyproject.toml`. The first entry of `CHANGELOG.md` has the same number, a test checks it. Run `uv lock` after the change.
- Minimum versions in `pyproject.toml` are the versions the tests ran with.
