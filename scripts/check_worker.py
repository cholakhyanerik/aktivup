"""Run the site in a local Cloudflare Worker and use it like people do. Takes less than a minute.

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
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, suppress
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPConnection
from http.cookiejar import CookieJar
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from PIL import Image
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
START = 90  # seconds, the very first start also installs the packages
ALARM = 20  # seconds for the daily alarm that is already late
STRANGER = "203.0.113.7"  # guesses the password of the club
LANGS = ("hy", "ru", "en")
PUBLIC = ("/", "/hikes", "/trip/{trip}", "/book", "/news", "/gallery", "/calendar.ics", "/healthz")
CLUB = ("/admin/", "/admin/trips", "/admin/trips/{trip}", "/admin/news", "/admin/helpers", "/admin/photos")
CLUB += ("/admin/settings", "/admin/story", "/admin/trips/{trip}/people", "/admin/trips/{trip}/people/table")
SITE = "aktivuphiking.com"  # the local Cloudflare takes it from wrangler.jsonc
MAIL = "club@example.com"  # nothing is sent there, the local Cloudflare writes letters into files
HELPER = ("/events/", "/events/new", "/events/news/new")
STRANGE = ("/uploads/" + "a" * 1500 + ".jpg", "/uploads/", "/uploads/../healthz", "/static/none")
PRIVATE = ("/static/img/sign.jpg", "/static/img/yeranos.jpg", "/db.py", "/schema.sql", "/templates/base.html")


class Browser:
    """Keeps cookies and sends the CSRF key, as a real browser does."""

    def __init__(self, base: str, **headers):
        self.base, self.headers = base, headers
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def twin(self) -> Browser:
        """The same person in another tab."""
        other = Browser(self.base, **self.headers)
        other.opener = self.opener
        return other

    def get(self, path: str, data: bytes | None = None, **headers) -> tuple[int, dict, bytes]:
        request = Request(self.base + path, data, self.headers | headers)
        try:
            answer = self.opener.open(request, timeout=30)
        except HTTPError as error:
            answer = error
        with answer:
            return answer.status, answer.headers, answer.read()

    def ask(self, path: str, data: bytes | None = None, **headers) -> tuple[int, dict, str]:
        status, sent, body = self.get(path, data, **headers)
        return status, sent, body.decode(errors="replace")

    def key(self) -> dict:
        return {"csrf": re.search(r'name="csrf" value="([^"]+)"', self.ask("/events/login")[2])[1]}

    def post(self, path: str, form: dict, **headers) -> tuple[int, str]:
        status, _, page = self.ask(path, urlencode(self.key() | form).encode(), **headers)
        return status, page

    def send(self, path: str, form: dict, field: str, *photos: bytes) -> tuple[int, str]:
        """A form with photos, byte for byte as browsers write it: also the empty fields and no photo."""
        line = secrets.token_hex(16)
        parts = [(f'"{name}"', str(value).encode()) for name, value in (self.key() | form).items()]
        parts += [(f'"{field}"; filename="photo.jpg"\r\nContent-Type: image/jpeg', photo) for photo in photos]
        if not photos:
            parts.append((f'"{field}"; filename=""\r\nContent-Type: application/octet-stream', b""))
        rows = (
            f"--{line}\r\nContent-Disposition: form-data; name={head}\r\n\r\n".encode() + data + b"\r\n"
            for head, data in parts
        )
        body, kind = b"".join(rows) + f"--{line}--\r\n".encode(), f"multipart/form-data; boundary={line}"
        status, _, page = self.ask(path, body, **{"Content-Type": kind})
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


def wrangler() -> str:
    """The version from worker/package.json. Without it npx would take the newest one from the internet."""
    tools = ROOT / "worker" / "node_modules" / ".bin"
    if not shutil.which("wrangler", path=tools):
        subprocess.run([shutil.which("npm"), "ci"], cwd=ROOT / "worker", check=True)
    return shutil.which("wrangler", path=tools)


def worker(folder: Path, page: str = "/healthz"):
    """The site with the data from this folder."""
    command = [shutil.which("uv"), "run", "pywrangler", "dev", "--env-file", str(folder / "secrets")]
    return serving([*command, "--persist-to", str(folder / "state")], ROOT / "worker", folder, page)


@contextmanager
def serving(command: list[str], project: Path, folder: Path, page: str):
    """Runs `wrangler dev` during the block and gives its address when this page opens."""
    port, log = free_port(), folder / "worker.log"
    command = [*command, "--port", str(port), "--ip", "127.0.0.1"]
    env = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    env |= {"WRANGLER_HIDE_BANNER": "true", "WRANGLER_SEND_METRICS": "false"}
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            command, cwd=project, env=env, stdout=output, stderr=output, start_new_session=True
        )
        try:
            wait(process, Browser(f"http://127.0.0.1:{port}"), page, log)
            yield f"http://127.0.0.1:{port}"
        finally:
            stop(process)


def wait(process: subprocess.Popen, browser: Browser, page: str, log: Path) -> None:
    deadline = time.monotonic() + START
    while process.poll() is None and time.monotonic() < deadline:
        try:
            if browser.ask(page)[0] == 200:
                return
        except URLError, OSError:
            pass
        time.sleep(0.5)
    raise SystemExit(f"FAIL the Worker does not start:\n{log.read_text(encoding='utf-8')[-3000:]}")


# ---------- letters ----------
def letters(log: Path) -> list[tuple[str, str]]:
    """Subject and text of every letter the Worker has sent since its start."""
    found = re.findall(r"^Subject: (.*)\s+Text: (.*)$", log.read_text(encoding="utf-8"), re.MULTILINE)
    return [(subject, Path(file).read_text(encoding="utf-8")) for subject, file in found]


def letter(log: Path, amount: int) -> tuple[str, str]:
    """The last of so many letters. A visitor does not wait for it, so it may come a moment later."""
    deadline = time.monotonic() + 10
    while len(found := letters(log)) < amount and time.monotonic() < deadline:
        time.sleep(0.2)
    return found[-1] if len(found) == amount else (f"{len(found)} letters instead of {amount}", "")


# ---------- checks ----------
def add_trip(club: Browser, name: str, seats: int, **more) -> str:
    """Returns the id of the new trip."""
    day = (date.today() + timedelta(days=30)).isoformat()
    form = {"name_hy": name, "country": "am", "kind": "climb", "date_from": day, "capacity": seats}
    before = set(re.findall(r"/admin/trips/([0-9a-f]{8})", club.ask("/admin/trips")[2]))
    status, page = club.post("/admin/trips/new", form | more)
    new = set(re.findall(r"/admin/trips/([0-9a-f]{8})", page)) - before
    if len(new) != 1:
        raise SystemExit(f"FAIL the trip {name} is not added, the site answers {status}: {page[-300:]}")
    return new.pop()


def book(browser: Browser, trip: str, name: str, seats: int = 1) -> tuple[int, str]:
    return browser.post("/book", {"trip": trip, "name": name, "phone": "+374 94 000000", "seats": seats})


def guess(browser: Browser, **headers) -> int:
    return browser.post("/admin/login", {"password": "wrong"}, **headers)[0]


def picture() -> bytes:
    """Several megabytes from a phone held upright, with the things a photo on the site must not have."""
    file, notes = BytesIO(), Image.Exif()
    notes[0x0112] = 6  # turn it when you show it
    notes[0x8298] = notes[0x010E] = "secret"  # copyright, the only thing Cloudflare keeps, and description
    noise = Image.effect_noise((4000, 3000), 60).convert("RGB")
    noise.save(file, "JPEG", quality=90, exif=notes, comment=b"secret")
    return file.getvalue()


def uploads(page: str) -> list[str]:
    """Addresses of the photos on a page, without the small copies."""
    return re.findall(r'src="(/uploads/[^"]+)"', page)


def with_photos(club: Browser, helper: Browser, visitor: Browser, seen: dict):
    photo = picture()
    with ThreadPoolExecutor(2) as people:  # two forms of 18 MB do not fit into the memory together
        padded = photo + bytes(9_000_000)
        both = [
            *people.map(lambda who: who.send("/admin/photos", {}, "photos", padded)[0], (club, club.twin()))
        ]
    yield f"two big uploads at once wait for each other {both}", both == [200, 200]
    first, second = uploads(visitor.ask("/gallery")[2])
    small = first.replace(".jpg", "-s.jpg")
    big, little = (visitor.get(path) for path in (first, small))
    sizes = [Image.open(BytesIO(body)).size for _, _, body in (big, little)]
    yield (
        f"a photo of {len(photo) / 1e6:.0f} MB becomes two light ones, upright {sizes}",
        all(width < height for width, height in sizes) and max(sizes[1]) == 960 and len(big[2]) <= 300_000,
    )
    yield "nothing hidden stays in a photo", b"secret" in photo and b"secret" not in big[2] + little[2]
    yield "a phone is offered the small copy", f"{small} 720w" in visitor.ask("/gallery")[2]
    headers = big[1]
    yield (
        "a photo is kept by the browser and has our headers",
        "max-age=31536000" in headers["Cache-Control"]
        and "default-src 'self'" in headers["Content-Security-Policy"]
        and visitor.ask(first, **{"If-None-Match": headers["ETag"]})[0] == 304,
    )
    numbers = re.findall(r'action="/admin/photos/(\d+)"', club.ask("/admin/photos")[2])
    club.post(f"/admin/photos/{numbers[1]}", {"action": "first"})
    yield "another photo becomes the first", uploads(visitor.ask("/")[2])[0] == second
    club.post(f"/admin/photos/{numbers[0]}", {"action": "delete"})
    yield "a deleted photo is gone", [visitor.get(path)[0] for path in (first, small)] == [404, 404]

    story = {f"{field}_{lang}": f"{field} {lang}" for field in ("title", "lead") for lang in LANGS}
    story |= {f"text_{lang}": "" for lang in LANGS}
    club.send("/admin/story", story, "image", photo)
    alone = club.send("/admin/story", story | {"lead_hy": "alone"}, "image")[0]
    page = visitor.ask("/")[2]
    [_, own] = uploads(page)
    club.send("/admin/story", story | {"no_image": "1"}, "image")
    yield (
        "the club changes the text about itself in all languages, and the photo",
        "lead hy" in page and alone == 422 and visitor.get(own)[0] == 404 and own not in visitor.ask("/")[2],
    )

    day = (date.today() + timedelta(days=9)).isoformat()
    event = {"title": "Lake", "country": "am", "kind": "day", "date_from": day}
    helper.send("/events/new", event, "image", photo)
    page = helper.ask("/events/")[2]
    shown, seen["event"] = uploads(page), re.search(r'href="/trip/(\w+)"', page)[1]
    yield "a helper adds an event with a photo", len(shown) == 1 and visitor.get(shown[0])[0] == 200
    page = helper.send(f"/events/{seen['event']}", event | {"title": "Lake Sevan", "plan": ""}, "image")[1]
    yield "a change of the text keeps the photo", "Lake Sevan" in page and uploads(page) == shown
    refused = helper.send("/events/new", event | {"title": ""}, "image", photo)[0]
    fake = helper.send("/events/new", event, "image", b"<svg/>")[0]
    named = helper.send("/events/new", event, "image", second.removeprefix("/").encode())[0]
    answers = refused, fake, named
    yield f"wrong forms and files that are not photos are refused {answers}", answers == (422,) * 3
    status = visitor.send("/admin/photos", {}, "photos", photo)[0]
    yield f"a stranger cannot upload {status}", status == 400
    status = club.send("/admin/photos", {}, "photos", *[b"x"] * 31)[0]
    yield f"too many photos in one form are refused {status}", status == 413
    odd = [visitor.get(path)[0] for path in STRANGE] + [visitor.get(second, **{"If-None-Match": "abc"})[0]]
    yield f"strange addresses of photos do not break the site {odd}", set(odd) <= {200, 404}
    seen["photos"] = [second, *shown]


def unfinished(base: str, size: int) -> int:
    """Announces a form and sends one byte: others must not wait for the rest, and the site not forever."""
    connection = HTTPConnection(base.removeprefix("http://"), timeout=30)
    with closing(connection):
        connection.request("POST", "/events/login", b"x", {"Content-Length": str(size)})
        return connection.getresponse().status


def first_day(base: str, password: str, seen: dict):
    waiting = [ThreadPoolExecutor(1).submit(unfinished, base, size) for size in (17_000_000, 60_000)]
    club, helper, visitor = Browser(base), Browser(base), Browser(base)
    _, page = club.post("/admin/login", {"password": password})
    yield "the club signs in with the password from the secret", 'action="/admin/logout"' in page
    seen |= {"club": club, "visitor": visitor, "trip": add_trip(club, "Aragats", 1)}

    club.ask("/lang/en")  # letters come in the language of the club
    page = club.post("/admin/settings/mail", {"mail": MAIL})[1]
    subject, text = letter(seen["log"], 1)
    known = f"{SITE}/admin/" in text and MAIL in page
    yield f"the club gets a trial letter with the address of the site: {subject}", known
    early = add_trip(club, "Hatis", 3)
    book(visitor, early, "Tigran")
    subject, text = letter(seen["log"], 2)
    yield f"a letter about a request nobody sent: {subject}", "Hatis" in subject and "/admin/#b1" in text
    yield "names and phones are not in the letter", not re.search("Tigran|000000|^$", text)
    number = re.search(r'action="/admin/bookings/(\d+)/delete"', club.ask("/admin/")[2])[1]
    club.post(f"/admin/bookings/{number}/delete", {})

    with ThreadPoolExecutor(2) as people:  # one seat, two people at the same moment
        two = [*people.map(lambda name: book(Browser(base), seen["trip"], name), ("Ani", "Aram"))]
    statuses = re.findall(r'<option value="(\w+)" selected', club.ask("/admin/")[2])
    yield "one seat goes to one person, the other waits", sorted(statuses) == ["new", "wait"]
    yield "both see their request", all(status == 200 for status, _ in two)

    small = add_trip(club, "Azhdahak", 2)
    status, _ = book(visitor, small, "Karen", 3)
    yield "three people do not fit into two seats", status == 422 and "Karen" not in club.ask("/admin/")[2]
    book(visitor, small, "Vardan")
    seen["over"] = small
    secret = add_trip(club, "Hidden", 5, hidden="on")
    yield "a hidden trip is not shown", visitor.ask(f"/trip/{secret}")[0] == 404

    _, page = club.post("/admin/helpers", {"name": "Lilit"})
    code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", page)[0]
    _, page = helper.post("/events/login", {"code": code})
    yield "a helper signs in with a code", 'action="/events/logout"' in page
    helper.post("/events/news/new", {"title_hy": "News of Lilit", "text_hy": "Text"})
    yield "news of a helper are on the site", "News of Lilit" in visitor.ask("/news")[2]

    yield from with_photos(club, helper, visitor, seen)

    with ThreadPoolExecutor(3) as people:
        jobs = [people.submit(who.opens, pages, seen["trip"]) for who, pages in
                ((Browser(base), PUBLIC), (club, CLUB), (helper, HELPER))]  # fmt: skip
        broken = [text for job in jobs for text in job.result()]
    yield f"all pages open in three languages {broken or ''}", not broken

    font = visitor.ask("/static/fonts/google-sans-latin-6.woff2")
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

    status, page = club.send("/admin/photos", {}, "photos", bytes(27_000_000))
    yield (
        f"photos that are too big together are refused with a reason {status}",
        status == 413 and "25" in page,
    )
    fields = visitor.ask("/book", b"a&" * 300_000)
    yield f"a form of many empty fields is refused {fields[0]}", fields[0] == 413
    # a new false address every time must not help. Only CF-Connecting-IP is written by Cloudflare itself
    stranger = Browser(base, **{"CF-Connecting-IP": STRANGER})
    tries = [
        guess(stranger, **{"X-Forwarded-For": f"198.51.100.{n}", "CF_Connecting_IP": f"{n}"})
        for n in range(11)
    ]
    yield "guessing the password stops after ten times", tries == [200] * 10 + [429]
    other = Browser(base, **{"CF-Connecting-IP": "203.0.113.8"})
    yield "another visitor can still sign in", guess(other) == 200
    answers = [each.result() for each in waiting]
    yield f"forms that never end stopped nobody and are refused {answers}", answers == [413, 400]


# ---------- a night without visitors ----------
@contextmanager
def database(folder: Path, name: str):
    """A database of the local Cloudflare, while the Worker is stopped."""
    [file] = [file for file in (folder / "state" / "v3").glob(name) if file.stem != "metadata"]
    with closing(sqlite3.connect(file, isolation_level=None)) as conn:
        free(conn)
        yield conn


def alarm(folder: Path):
    """The alarms of all objects. It can be read while the Worker runs."""
    return closing(sqlite3.connect(folder / "state/v3/do/aktivup-Site/metadata.sqlite", isolation_level=None))


def free(conn: sqlite3.Connection) -> None:
    """Windows lets go of the files a moment after the end of the program."""
    for _ in range(50):
        with suppress(sqlite3.OperationalError):
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("ROLLBACK")
            return
        time.sleep(0.2)


def night(folder: Path, seen: dict):
    """The trip of Vardan is long over and the alarm is due. Nobody opens the site, only Cloudflare does."""
    unused, needed = (path.removeprefix("/") for path in seen["photos"])
    with database(folder, "do/aktivup-Site/*.sqlite") as site:
        over = (seen["over"],)
        site.execute("UPDATE bookings SET created_at = '2026-01-01T10:00:00Z' WHERE trip_id = ?", over)
        site.execute("UPDATE trips SET date_from = '2026-01-05', date_to = '2026-01-05' WHERE id = ?", over)
        # as if the site had stopped in the middle: one photo is not needed any more, the other one is
        site.execute("DELETE FROM photos WHERE file = ?", (unused,))
        for file in unused, needed:
            site.execute("INSERT INTO loose_files (file, since) VALUES (?, '2026-01-01')", (file,))
        planned = site.execute("SELECT value FROM _cf_METADATA WHERE key = 1").fetchone()[0]
        site.execute("UPDATE _cf_METADATA SET value = ? WHERE key = 1", (time.time_ns(),))
    with alarm(folder) as clock:
        free(clock)
        clock.execute("UPDATE _cf_ALARM SET scheduled_time = ?", (time.time_ns(),))
    at = datetime.fromtimestamp(planned / 1e9, timezone(timedelta(hours=4)))
    yield f"the alarm is set for the night in Yerevan, {at:%H:%M}", (at.hour, at.minute) == (0, 5)

    with worker(folder, "/static/css/site.css"):  # this page does not wake the site
        deadline, again = time.monotonic() + ALARM, 0
        while again < time.time_ns() and time.monotonic() < deadline:
            time.sleep(0.5)
            with suppress(sqlite3.Error), alarm(folder) as clock:
                again = (clock.execute("SELECT scheduled_time FROM _cf_ALARM").fetchone() or (0,))[0]
    yield "the alarm set the next one", again == planned
    with database(folder, "do/aktivup-Site/*.sqlite") as site:
        people = site.execute("SELECT name, phone != '' FROM bookings ORDER BY name").fetchall()
        yield "an old name is erased without visitors", people == [("", 0), ("Ani", 1), ("Aram", 1)]
        yield "no photo waits for a decision", not site.execute("SELECT file FROM loose_files").fetchall()
    with database(folder, "r2/miniflare-R2BucketObject/*.sqlite") as bucket:
        files = {key for (key,) in bucket.execute("SELECT key FROM _mf_objects")}
    yield "only needed photos are left in R2", files == {needed, needed.replace(".jpg", "-s.jpg")}


def next_day(base: str, seen: dict):
    club, visitor = seen["club"], seen["visitor"]
    club.base = visitor.base = base
    page = club.ask("/admin/")[2]
    yield (
        "after a restart the club is still signed in and sees the requests",
        "Ani" in page and "Aram" in page,
    )
    yield "the photos are there too", uploads(visitor.ask("/trip/" + seen["event"])[2]) == seen["photos"][1:]
    stranger = Browser(base, **{"CF-Connecting-IP": STRANGER})
    yield "after a restart the password still cannot be guessed", guess(stranger) == 429
    status, page = book(visitor, seen["trip"], "Gor")
    waiting = re.findall(r'<option value="(\w+)" selected', club.ask("/admin/")[2]).count("wait")
    yield "the seat is still taken", status == 200 and waiting == 2


def report(checks) -> bool:
    fine = True
    for text, good in checks:
        print("OK  " if good else "FAIL", text, flush=True)
        fine &= good
    return fine


def main() -> int:
    if not shutil.which("npx"):
        print("FAIL Node.js is not installed")
        return 1
    wrangler()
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
        seen["log"] = folder / "worker.log"
        with worker(folder) as base:
            fine &= report(first_day(base, password, seen))
        fine &= report(night(folder, seen))
        with worker(folder) as base:
            fine &= report(next_day(base, seen))
    shutil.rmtree(ROOT / "worker" / ".wrangler" / "tmp" / "email", ignore_errors=True)  # the trial letters
    return 0 if fine else 1


if __name__ == "__main__":
    sys.exit(main())
