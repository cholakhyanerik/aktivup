"""Страница /healthz: по ней сервер и мониторинг узнают, что сайт работает."""

import sqlite3
import time
from contextlib import closing
from datetime import timedelta

import pytest

from aktivup import db, store


def test_healthy_site_says_ok(visitor):
    response = visitor.get("/healthz")
    assert response.status_code == 200 and response.text == "ok\n"
    assert response.headers["Cache-Control"] == "no-store", "Cloudflare не должен отвечать за сайт"
    assert "Set-Cookie" not in response.headers


def damage(database):
    database.write_bytes(b"garbage " * 1000)


def lose(database):
    """Файл пропал: SQLite молча создаст пустой."""
    database.unlink()


@pytest.mark.parametrize("breakage", [damage, lose])
@pytest.mark.parametrize("new_day", [False, True], ids=["same day", "first request of a day"])
def test_broken_database_is_seen_and_not_described(app, visitor, monkeypatch, caplog, breakage, new_day):
    visitor.get("/healthz")
    if new_day:  # раньше страницы работает store.forget_old(), и ошибка случится уже в ней
        tomorrow = store.today() + timedelta(days=1)
        monkeypatch.setattr(store, "today", lambda: tomorrow)
    breakage(app.config["DATABASE"])
    response = visitor.get("/healthz")
    assert response.status_code == 503 and response.text == "database error\n"
    assert "healthz: " in caplog.text, "причина видна в журнале"


def test_read_only_database_is_not_healthy(app, visitor):
    """После сбоя диска Linux оставляет его только для чтения: заявки не сохраняются."""
    database = app.config["DATABASE"]
    database.chmod(0o444)
    try:
        with pytest.raises(sqlite3.OperationalError):
            visitor.post("/book", {"trip": "elbrus", "name": "Ani", "phone": "094112233", "seats": "1"})
        assert visitor.get("/healthz").status_code == 503
    finally:
        database.chmod(0o644)


def test_check_writes_nothing(app, visitor):
    """flask restore останавливается, если в базу кто-то пишет: проверка раз в минуту ему не мешает."""
    with closing(db.connect(app.config["DATABASE"])) as other:
        before = other.execute("PRAGMA data_version").fetchone()[0]
        visitor.get("/healthz")
        assert other.execute("PRAGMA data_version").fetchone()[0] == before


def test_site_that_cannot_save_a_request_is_not_healthy(app, visitor):
    """Страницы открываются, а заявку записать нельзя."""
    with closing(db.connect(app.config["DATABASE"])) as other:
        other.execute("BEGIN IMMEDIATE")
        assert visitor.get("/hikes").status_code == 200
        started = time.monotonic()
        assert visitor.get("/healthz").status_code == 503
        assert time.monotonic() - started < 5, "проверка не держит поток сервера все 10 секунд"
        other.execute("ROLLBACK")
    assert visitor.get("/healthz").status_code == 200, "база освободилась, и сайт снова здоров"


@pytest.mark.parametrize("table", ["settings", "trips", "bookings"])
def test_one_damaged_table_is_enough(app, visitor, table):
    database = app.config["DATABASE"]
    with closing(db.connect(database)) as conn:
        [page] = conn.execute("SELECT rootpage FROM sqlite_master WHERE name = ?", (table,)).fetchone()
        [size] = conn.execute("PRAGMA page_size").fetchone()
    data = bytearray(database.read_bytes())
    data[(page - 1) * size : page * size] = b"\xff" * size
    database.write_bytes(data)
    assert visitor.get("/healthz").status_code == 503
