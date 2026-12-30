"""Сайт на базе Durable Object. Среды Cloudflare здесь нет, её целиком проверяет scripts/check_worker.py."""

import json
import re
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import BEFORE_0_19, PASSWORD_HASH, Browser

from aktivup import CSP, YEAR, create_app, db, i18n, store
from aktivup.durable import Database

ROOT = Path(__file__).parents[1]
SITE = ROOT / "src" / "aktivup"


class Refused(Exception):
    """В Cloudflare здесь JsException."""


class Storage:
    """ctx.storage с его правилами: что запрещено и чем становятся значения, проверено в настоящем Worker."""

    def __init__(self):
        self.base = sqlite3.connect(":memory:", isolation_level=None)
        self.base.execute("PRAGMA foreign_keys = ON")
        self.sql = self

    def exec(self, query, *values):
        if re.match(
            r"\s*(BEGIN|COMMIT|ROLLBACK|SAVEPOINT|VACUUM|PRAGMA (?!table_info))", query, re.IGNORECASE
        ):
            raise Refused(f"not authorized: {query}")
        try:
            if ";" in query:
                self.base.executescript(query)
                return self.answer([], [])
            answer = self.base.execute(query, [*map(self.value, values)])
            return self.answer([column[0] for column in answer.description or []], answer.fetchall())
        except sqlite3.Error as error:
            raise Refused(str(error)) from error

    @staticmethod
    def value(value):
        if isinstance(value, bool):
            return str(value).lower()
        return float(value) if isinstance(value, int) else value

    @staticmethod
    def answer(names, rows):
        return SimpleNamespace(columnNames=names, raw=lambda: SimpleNamespace(toArray=lambda: rows))

    def transactionSync(self, work):
        self.base.execute("BEGIN")
        try:
            work()
        except BaseException:
            self.base.execute("ROLLBACK")
            raise
        self.base.execute("COMMIT")


def start(storage, folder):
    config = {"TESTING": True, "DATA_DIR": folder, "SECRET_KEY": "k" * 32}
    return create_app(config | {"DATABASE": Database(storage, Refused)})


@pytest.fixture
def storage():
    return Storage()


@pytest.fixture
def empty_app(storage, tmp_path):
    """visitor, club и helper из conftest.py открывают этот же сайт."""
    app = start(storage, tmp_path)
    with app.app_context():
        store.set_setting("password", PASSWORD_HASH)
    return app


ANI = {"trip": "elbrus", "name": "Ani", "phone": "094112233", "seats": "1"}


@pytest.mark.parametrize("lang", i18n.LANGS)
def test_every_page_opens(visitor, club, helper, lang):
    pages = {
        visitor: "/ /hikes /trip/elbrus /book /news /gallery /calendar.ics /trip/elbrus.ics /healthz",
        club: "/admin/ /admin/trips /admin/trips/new /admin/trips/elbrus /admin/news /admin/news/new"
        " /admin/trips/elbrus/people /admin/trips/elbrus/people/table"
        " /admin/helpers /admin/photos /admin/settings",
        helper: "/events/ /events/new /events/news/new",
    }
    for browser, urls in pages.items():
        browser.get(f"/lang/{lang}")
        for url in urls.split():
            browser.html(url)


def test_seats_queue_and_answers_of_the_club(visitor, club, rows):
    for name, seats in ("Ani", "4"), ("Karen", "2"), ("Lilit", "1"), ("Aram", "1"):
        visitor.post("/book", ANI | {"name": name, "seats": seats})
    people = [(item["name"], item["status"]) for item in rows()]
    assert people == [("Ani", "new"), ("Lilit", "new"), ("Aram", "wait")], "Karen хотел больше, чем осталось"
    club.post("/admin/bookings/1", {"status": "off", "row": "1"})
    club.post("/admin/bookings/3", {"status": "ok", "row": "1", "paid": "on"})
    assert [(item["status"], item["paid"]) for item in rows()] == [("off", 0), ("new", 0), ("ok", 1)]


def test_hidden_stays_hidden(visitor, club):
    """True без перевода в число лёг бы в базу текстом, и отметка перестала бы действовать."""
    club.post("/admin/news/new", {"title_hy": "Գաղտնի", "text_hy": "-", "hidden": "on"})
    assert "Գաղտնի" not in visitor.html("/news") and "Գաղտնի" in club.html("/admin/news")


def test_failed_change_leaves_nothing(empty_app):
    @db.atomic
    def half():
        store.set_setting("payment", "half")
        raise ValueError("stop")

    with empty_app.app_context():
        with pytest.raises(ValueError, match="stop"):
            half()
        assert store.settings()["payment"] == ""


def test_restart_keeps_everything(app, storage, tmp_path, visitor, rows):
    visitor.post("/book", ANI)
    before = rows()
    again = start(storage, tmp_path / "other")
    with again.app_context():
        assert store.bookings() == before and len(before) == 1
        assert db.version(db.get()) == db.VERSION


def test_database_of_the_previous_version_opens(app, storage, tmp_path, visitor):
    visitor.post("/book", ANI)
    storage.base.executescript(f"{BEFORE_0_19} UPDATE bookings SET token = 'old-secret';")
    again = start(storage, tmp_path / "other")
    assert Browser(again).get("/request/old-secret").status_code == 200
    with again.app_context():
        assert db.version(db.get()) == db.VERSION
        assert "old-secret" not in str(store.bookings())


def test_broken_database_is_seen_in_healthz(visitor, storage):
    storage.base.execute("DROP TABLE bookings")
    response = visitor.get("/healthz")
    assert response.status_code == 503 and response.text == "database error\n"


def test_rows_are_like_in_sqlite(storage):
    row = Database(storage, Refused).execute("SELECT 1 AS id, NULL AS price, 'Sis' AS name").fetchone()
    assert dict(row) == {"id": 1, "price": None, "name": "Sis"}
    assert row["name"] == row[2] == "Sis" and tuple(row) == (1, None, "Sis")


# ---------- настройки Worker ----------
def test_pictures_with_faces_are_not_published():
    """Чего нет в git, того не должно быть и в Cloudflare."""
    ignored = (SITE / ".assetsignore").read_text(encoding="utf-8").split("!/static\n")[1].split()
    secret = [
        line.removeprefix("src/aktivup")
        for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.startswith("src/aktivup/static/")
    ]
    assert ignored == secret and len(secret) == 2


def test_files_from_cloudflare_have_the_headers_of_the_site(visitor):
    rules = dict(
        re.findall(r"^  ([\w-]+): (.+)$", (SITE / "_headers").read_text(encoding="utf-8"), re.MULTILINE)
    )
    assert rules["Content-Security-Policy"] == CSP.format(nonce="")
    assert rules.pop("Cache-Control") == f"public, max-age={YEAR}"
    response = visitor.get("/static/css/site.css")
    assert {name: response.headers[name] for name in rules} == rules


def test_worker_settings_are_safe():
    text = (ROOT / "worker" / "wrangler.jsonc").read_text(encoding="utf-8")
    config = json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE))
    assert config["observability"] == {"enabled": False}, "в журнал попали бы личные ссылки /request/…"
    assert config["secrets"]["required"] == ["AKTIVUP_SECRET_KEY", "AKTIVUP_PASSWORD_HASH"]
    assert not set(config["vars"]) & set(config["secrets"]["required"])
    [mail] = config["send_email"]
    assert mail["allowed_sender_addresses"] == [config["vars"]["AKTIVUP_SENDER"]]
