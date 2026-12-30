"""Return the database of the site in Cloudflare to an earlier moment, at most 30 days back.

    uv run python scripts/return_database.py "2026-12-29 18:00"      Yerevan time
    uv run python scripts/return_database.py <bookmark>              undo: the command prints it

Everything written after that moment is lost: requests, trips, news, helper codes. The password of the club
stays the current one. Photos are not in the database: those deleted since then do not come back, those
added since then stay in R2, see .claude/rules/deploy.md.

Needs Node.js and the wrangler login of the owner (`npx wrangler login`). The command starts a tiny Worker
on this computer that calls Keeper in worker/entry.py. Keeper is not reachable from the internet.
"""

import json
import re
import secrets
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

from check_worker import serving

YEREVAN = timezone(timedelta(hours=4))
BOOKMARK = re.compile(r"[\w-]{30,}")  # like 0000007b-0000b26e-00001538-0c3e87bb37b3db5cc52eedb93cd3b96b
DAYS = 30
TRIES = 5
CALL = """export default {
  async fetch(request, env) {
    const [, key, method] = new URL(request.url).pathname.split("/");
    if (key !== "%s") return new Response("ready");
    try {
      return new Response(await env.KEEPER[method](...(await request.json())));
    } catch (error) {
      return new Response(String(error), { status: 500 });
    }
  },
};
"""


def moment(text: str) -> int | str:
    """What Keeper understands: a bookmark or milliseconds since 1970."""
    if BOOKMARK.fullmatch(text):
        return text
    when, now = datetime.fromisoformat(text), datetime.now(YEREVAN)
    if not when.tzinfo:
        when = when.replace(tzinfo=YEREVAN)
    if not now - timedelta(days=DAYS) < when < now:
        raise ValueError(f"Cloudflare keeps only the last {DAYS} days")
    return int(when.timestamp() * 1000)


def return_to(target: int | str, name: str = "aktivup") -> None:
    key = secrets.token_urlsafe(16)  # no other page open in a browser here may call it
    keeper = {"binding": "KEEPER", "service": name, "entrypoint": "Keeper", "remote": True}
    config = {"name": f"{name}-return", "main": "call.mjs", "compatibility_date": "2026-12-22"}
    with TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        (folder / "call.mjs").write_text(CALL % key, encoding="utf-8")
        text = json.dumps(config | {"services": [keeper]})
        (folder / "wrangler.json").write_text(text, encoding="utf-8")
        with serving([shutil.which("npx"), "--yes", "wrangler", "dev"], folder, folder, "/") as base:
            for _ in range(TRIES):  # the first call may come before the connection; asking twice is harmless
                done, answer = call(f"{base}/{key}/return_to", target)
                if done:
                    break
                time.sleep(1)
            else:
                raise SystemExit(
                    f"FAIL {answer}\nThe return may be planned already: then it happens at the next restart."
                )
            # printed before the restart: without this bookmark there is no way back
            print(f"To undo: uv run python scripts/return_database.py {answer}", flush=True)
            # the restart breaks this very call, so its error says nothing: look at the site
            call(f"{base}/{key}/restart")
            print("The site restarts with the database of that moment. Look at it.")
            print("Helper codes are the old ones too: close again those that were closed since then.")


def call(address: str, *values) -> tuple[bool, str]:
    try:
        with build_opener(ProxyHandler({})).open(address, json.dumps(values).encode(), timeout=60) as answer:
            return True, answer.read().decode()
    except HTTPError as error:
        return False, error.read().decode()
    except (OSError, HTTPException) as error:
        return False, f"{type(error).__name__}: {error}"


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        target = moment(sys.argv[1])
    except ValueError as error:
        print("FAIL", error)
        return 2
    return_to(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
