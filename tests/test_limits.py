from types import SimpleNamespace

import pytest
from conftest import Browser
from werkzeug.exceptions import TooManyRequests

from aktivup import create_app, db, limits


@pytest.fixture
def clock(app, monkeypatch):
    """Включает ограничения, которые в остальных тестах выключены, и даёт часы, которые можно перевести."""
    now = SimpleNamespace(value=1_800_000_000.5)
    monkeypatch.setattr(limits, "time", SimpleNamespace(time=lambda: now.value))
    app.config["TESTING"] = False
    return now


def guess(visitor, address):
    data = {"password": "wrong-password"}
    return visitor.post("/admin/login", data, environ_base={"REMOTE_ADDR": address}).status_code


@pytest.mark.parametrize(
    ("addresses", "stranger"),
    [
        (["203.0.113.7"] * 10, "203.0.113.8"),
        ([f"2001:db8:0:1::{n}" for n in range(1, 11)], "2001:db8:0:2::1"),
        (["::ffff:203.0.113.7"] * 10, "::ffff:203.0.113.8"),
    ],
    ids=["ipv4", "ipv6 network", "ipv4 inside ipv6"],
)
def test_guessing_stops_for_one_visitor_only(visitor, clock, addresses, stranger):
    assert {guess(visitor, address) for address in addresses} == {200}
    same = addresses[0].replace("::1", "::ffff:1") if addresses[0].startswith("2001") else addresses[0]
    assert guess(visitor, same) == 429
    assert guess(visitor, stranger) == 200


def test_big_ipv6_network_is_one_stranger_too(app, clock):
    def allowed(network):
        with app.test_request_context(environ_base={"REMOTE_ADDR": f"2001:db8:{network}::1"}):
            try:
                limits.check("login", 1, 900)
            except TooManyRequests:
                return False
            return True

    assert [allowed(f"0:{n}") for n in range(12)] == [True] * 10 + [False] * 2
    assert allowed("1:1"), "соседняя сеть /48 ни при чём"


def attempts(app):
    with app.app_context():
        return [tuple(row) for row in db.get().execute("SELECT mark, hits FROM attempts")]


def test_old_attempts_are_forgotten(app, visitor, clock):
    for n in range(4):
        guess(visitor, f"203.0.113.{n}")
    assert len(attempts(app)) == 4
    clock.value += 901
    assert guess(visitor, "203.0.113.99") == 200
    assert len(attempts(app)) == 1


def test_restart_does_not_give_new_attempts(app, visitor, clock, tmp_path):
    """В Cloudflare сайт засыпает через минуту-другую, и разбудить его может кто угодно."""
    for _ in range(11):
        last = guess(visitor, "203.0.113.7")
    assert last == 429
    again = Browser(create_app({"DATA_DIR": tmp_path}))
    assert guess(again, "203.0.113.7") == 429
    clock.value += 901
    assert guess(again, "203.0.113.7") == 200


def test_club_signs_in_when_the_disk_is_read_only(app, visitor, clock):
    """Диск сломался: телефоны людей нужны клубу именно сейчас."""
    files = [*app.config["DATA_DIR"].glob("aktivup.db*")]
    for file in files:
        file.chmod(0o444)
    try:
        assert visitor.login().request.path == "/admin/"
    finally:
        for file in files:
            file.chmod(0o644)


def test_database_has_no_addresses(app, visitor, clock):
    guess(visitor, "203.0.113.7")
    [(mark, hits)] = attempts(app)
    files = b"".join(file.read_bytes() for file in app.config["DATA_DIR"].glob("aktivup.db*"))
    assert hits == 1 and mark.encode() in files and b"203.0.113.7" not in files


def test_database_of_the_previous_version_gets_the_counters(app, clock, tmp_path):
    with app.app_context():
        db.get().executescript("DROP TABLE attempts; DROP TABLE loose_files;")
    again = Browser(create_app({"DATA_DIR": tmp_path}))
    assert guess(again, "203.0.113.7") == 200
