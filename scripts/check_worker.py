"""Run the site in a local Cloudflare Worker and use it like people do. Takes about half a minute.

    uv run python scripts/check_worker.py

Needs Node.js. The database, the password and the keys are temporary: worker/.dev.vars and the local
data of `pywrangler dev` are not touched. Nothing is sent to Cloudflare.
"""

import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import date, timedelta
from http.client import HTTPConnection
from http.cookiejar import CookieJar
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
START = 90  # seconds, the very first start also installs the packages
LANGS = ("hy", "ru", "en")
PUBLIC = ("/", "/hikes", "/trip/{trip}", "/book", "/news", "/gallery", "/calendar.ics", "/healthz")
CLUB = ("/admin/", "/admin/trips", "/admin/trips/{trip}", "/admin/news", "/admin/helpers", "/admin/photos")
HELPER = ("/events/", "/events/new", "/events/news/new")
PRIVATE = ("/static/img/sign.jpg", "/static/img/yeranos.jpg", "/db.py", "/schema.sql", "/templates/base.html")


class Browser:
    """Keeps cookies and sends the CSRF key, as a real browser does."""

    def __init__(self, base: str, **headers):
        self.base, self.headers = base, headers
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def ask(self, path: str, data: bytes | None = None, **headers) -> tuple[int, dict, str]:
        request = Request(self.base + path, data, self.headers | headers)
        try:
            answer = self.opener.open(request, timeout=30)
        except HTTPError as error:
            answer = error
        with answer:
            return answer.status, answer.headers, answer.read().decode(errors="replace")

    def post(self, path: str, form: dict, **headers) -> tuple[int, str]:
        _, _, page = self.ask("/events/login")
        key = re.search(r'name="csrf" value="([^"]+)"', page)[1]
        status, _, page = self.ask(path, urlencode({"csrf": key, **form}).encode(), **headers)
        return status, page

    def opens(self, paths: tuple[str, ...], trip: str) -> list[str]:
        """What does not open in one of the languages."""
        broken = []
        for lang in LANGS:
            self.ask(f"/lang/{lang}")
            for path in paths:
                status, headers, page = self.ask(path.format(trip=trip))
                html = headers.get_content_type() == "text/html"
                if status != 200 or (html and f'<html lang="{lang}"' not in page):
                    broken.append(f"{lang} {path}: {status}")
        return broken


# ---------- the Worker ----------
def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def stop(process: subprocess.Popen) -> None:
    """The command starts npx, node and workerd: all of them have to go."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(20)


@contextmanager
def worker(folder: Path):
    """Starts the Worker with the data from this folder and gives its address."""
    port, log = free_port(), folder / "worker.log"
    command = [shutil.which("uv"), "run", "pywrangler", "dev", "--port", str(port), "--ip", "127.0.0.1"]
    command += ["--env-file", str(folder / "secrets"), "--persist-to", str(folder / "state")]
    env = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    env |= {"WRANGLER_HIDE_BANNER": "true", "WRANGLER_SEND_METRICS": "false"}
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            command, cwd=ROOT / "worker", env=env, stdout=output, stderr=output, start_new_session=True
        )
        try:
            wait(process, Browser(f"http://127.0.0.1:{port}"), log)
            yield f"http://127.0.0.1:{port}"
        finally:
            stop(process)


def wait(process: subprocess.Popen, browser: Browser, log: Path) -> None:
    deadline = time.monotonic() + START
    while process.poll() is None and time.monotonic() < deadline:
        try:
            if browser.ask("/healthz")[0] == 200:
                return
        except URLError, OSError:
            pass
        time.sleep(0.5)
    raise SystemExit(f"FAIL the Worker does not start:\n{log.read_text(encoding='utf-8')[-3000:]}")


# ---------- checks ----------
def add_trip(club: Browser, name: str, seats: int, **more) -> str:
    """Returns the id of the new trip."""
    day = (date.today() + timedelta(days=30)).isoformat()
    form = {"name_hy": name, "country": "am", "kind": "climb", "date_from": day, "capacity": seats}
    before = set(re.findall(r"/admin/trips/([0-9a-f]{8})", club.ask("/admin/trips")[2]))
    _, page = club.post("/admin/trips/new", form | more)
    [trip] = set(re.findall(r"/admin/trips/([0-9a-f]{8})", page)) - before
    return trip


def book(browser: Browser, trip: str, name: str, seats: int = 1) -> tuple[int, str]:
    return browser.post("/book", {"trip": trip, "name": name, "phone": "+374 94 000000", "seats": seats})


def too_big(base: str) -> int:
    """Announces 17 MB and sends one byte: the site has to answer without waiting for the rest."""
    connection = HTTPConnection(base.removeprefix("http://"), timeout=30)
    with closing(connection):
        connection.request("POST", "/events/login", b"x", {"Content-Length": str(17 * 1024 * 1024)})
        return connection.getresponse().status


def first_day(base: str, password: str, seen: dict):
    club, helper, visitor = Browser(base), Browser(base), Browser(base)
    _, page = club.post("/admin/login", {"password": password})
    yield "the club signs in with the password from the secret", 'action="/admin/logout"' in page
    seen |= {"club": club, "visitor": visitor, "trip": add_trip(club, "Aragats", 1)}

    with ThreadPoolExecutor(2) as people:  # one seat, two people at the same moment
        two = [*people.map(lambda name: book(Browser(base), seen["trip"], name), ("Ani", "Aram"))]
    statuses = re.findall(r'<option value="(\w+)" selected', club.ask("/admin/")[2])
    yield "one seat goes to one person, the other waits", sorted(statuses) == ["new", "wait"]
    yield "both see their request", all(status == 200 for status, _ in two)

    small = add_trip(club, "Azhdahak", 2)
    status, _ = book(visitor, small, "Karen", 3)
    yield "three people do not fit into two seats", status == 422 and "Karen" not in club.ask("/admin/")[2]
    secret = add_trip(club, "Hidden", 5, hidden="on")
    yield "a hidden trip is not shown", visitor.ask(f"/trip/{secret}")[0] == 404

    _, page = club.post("/admin/helpers", {"name": "Lilit"})
    code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", page)[0]
    _, page = helper.post("/events/login", {"code": code})
    yield "a helper signs in with a code", 'action="/events/logout"' in page
    helper.post("/events/news/new", {"title_hy": "News of Lilit", "text_hy": "Text"})
    yield "news of a helper are on the site", "News of Lilit" in visitor.ask("/news")[2]

    with ThreadPoolExecutor(3) as people:
        jobs = [people.submit(who.opens, pages, seen["trip"]) for who, pages in
                ((Browser(base), PUBLIC), (club, CLUB), (helper, HELPER))]  # fmt: skip
        broken = [text for job in jobs for text in job.result()]
    yield f"all pages open in three languages {broken or ''}", not broken

    font = visitor.ask("/static/fonts/logo-31.woff2")
    yield (
        "a font is kept for a year",
        (font[0], font[1]["Cache-Control"]) == (200, "public, max-age=31536000"),
    )
    style = visitor.ask("/static/css/site.css")[1]
    yield (
        "styles are checked every time and have our headers",
        ("max-age=0" in style["Cache-Control"] and "default-src 'self'" in style["Content-Security-Policy"]),
    )
    leaked = [path for path in PRIVATE if visitor.ask(path)[0] != 404]
    yield f"photos with faces and the code are not published {leaked or ''}", not leaked

    yield "a form that is too big is refused", too_big(base) == 413
    fields = visitor.ask("/book", b"a&" * 300_000)
    yield "a form of many empty fields is refused", fields[0] == 413
    # a new false address every time must not help. Only CF-Connecting-IP is written by Cloudflare itself
    stranger = Browser(base, **{"CF-Connecting-IP": "203.0.113.7"})
    tries = [
        stranger.post(
            "/admin/login",
            {"password": "wrong"},
            **{"X-Forwarded-For": f"198.51.100.{n}", "CF_Connecting_IP": f"{n}"},
        )[0]
        for n in range(11)
    ]
    yield "guessing the password stops after ten times", tries == [200] * 10 + [429]
    other = Browser(base, **{"CF-Connecting-IP": "203.0.113.8"})
    yield "another visitor can still sign in", other.post("/admin/login", {"password": "wrong"})[0] == 200


def next_day(base: str, seen: dict):
    club, visitor = seen["club"], seen["visitor"]
    club.base = visitor.base = base
    page = club.ask("/admin/")[2]
    yield (
        "after a restart the club is still signed in and sees the requests",
        "Ani" in page and "Aram" in page,
    )
    status, page = book(visitor, seen["trip"], "Gor")
    waiting = re.findall(r'<option value="(\w+)" selected', club.ask("/admin/")[2]).count("wait")
    yield "the seat is still taken", status == 200 and waiting == 2


def main() -> int:
    if not shutil.which("npx"):
        print("FAIL Node.js is not installed")
        return 1
    password, seen, fine = secrets.token_urlsafe(12), {}, True
    with TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        lines = {
            "AKTIVUP_SECRET_KEY": secrets.token_hex(32),
            # in a file for --env-file wrangler takes $name for a variable, .dev.vars is read as it is
            "AKTIVUP_PASSWORD_HASH": generate_password_hash(password).replace("$", r"\$"),
            "AKTIVUP_PROXY": "0",  # there is no https here
        }
        text = "".join(f"{key}='{value}'\n" for key, value in lines.items())
        (folder / "secrets").write_text(text, encoding="utf-8")
        for day in (lambda base: first_day(base, password, seen)), (lambda base: next_day(base, seen)):
            with worker(folder) as base:
                for text, good in day(base):
                    print("OK  " if good else "FAIL", text, flush=True)
                    fine &= good
    return 0 if fine else 1


if __name__ == "__main__":
    sys.exit(main())
