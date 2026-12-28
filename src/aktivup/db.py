"""SQLite: соединение на время запроса, схема и начальные данные."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, current_app, g

HERE = Path(__file__).parent


def connect(path) -> sqlite3.Connection:
    # isolation_level=None: транзакции открываем сами, см. transaction()
    conn = sqlite3.connect(path, isolation_level=None, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA secure_delete = ON")  # иначе удалённые имена остаются в файле базы
    return conn


def get() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


@contextmanager
def transaction():
    """Пишет всё или ничего. IMMEDIATE не даёт двум заявкам занять одно место."""
    conn = get()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def probe() -> None:
    """Ошибка, если в базу нельзя писать. Сама ничего не меняет.

    Именно UPDATE: для файла «только чтение» BEGIN IMMEDIATE молча открывает чтение и ошибки не даёт.
    """
    conn = get()
    conn.execute("PRAGMA busy_timeout = 1000")  # иначе у занятой базы четыре проверки заняли бы все потоки
    conn.execute("UPDATE bookings SET paid = paid WHERE id = -1")


def init_app(app: Flask) -> None:
    @app.teardown_appcontext
    def close(_error=None):
        if conn := g.pop("db", None):
            conn.close()

    conn = connect(app.config["DATABASE"])
    try:
        migrate(conn)
        if not conn.execute("SELECT 1 FROM settings").fetchone():
            seed(conn)
    finally:
        conn.close()


def migrate(conn: sqlite3.Connection) -> None:
    """Создаёт таблицы или дополняет базу прошлой версии сайта. Данные не трогает."""
    conn.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(trips)")}
    if "author_id" not in columns:
        conn.execute("ALTER TABLE trips ADD COLUMN author_id INTEGER REFERENCES helpers (id)")
    if conn.execute("PRAGMA user_version").fetchone()[0] < 1:
        conn.execute("VACUUM")  # до secure_delete удалённые имена оставались в файле, один раз вычищаем
        conn.execute("PRAGMA user_version = 1")


def seed(conn: sqlite3.Connection) -> None:
    """Заполняет пустую базу походами и фото из seed.json."""
    data = json.loads((HERE / "seed.json").read_text(encoding="utf-8"))
    conn.execute("BEGIN IMMEDIATE")
    conn.executemany("INSERT INTO settings (key, value) VALUES (?, ?)", data["settings"].items())
    for trip in data["trips"]:
        short, peak = trip["short"] or {}, trip["peak"] or [None, None]
        insert(
            conn,
            "trips",
            {
                "id": trip["id"],
                **{f"name_{lang}": text for lang, text in trip["name"].items()},
                **{f"short_{lang}": text for lang, text in short.items()},
                **{
                    key: trip[key]
                    for key in (
                        "country",
                        "kind",
                        "date_from",
                        "date_to",
                        "height",
                        "price",
                        "capacity",
                        "held",
                        "image",
                    )
                },
                "peak_x": peak[0],
                "peak_y": peak[1],
            },
        )
    for position, photo in enumerate(data["photos"]):
        captions = {f"caption_{lang}": text for lang, text in photo["caption"].items()}
        insert(conn, "photos", {"file": photo["file"], "position": position, **captions})
    conn.execute("COMMIT")


# Имена таблиц и колонок в этих двух функциях приходят только из кода, не от пользователя.
def insert(conn: sqlite3.Connection, table: str, values: dict) -> int:
    columns, marks = ", ".join(values), ", ".join("?" * len(values))
    return conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", [*values.values()]).lastrowid


def update(conn: sqlite3.Connection, table: str, row_id, values: dict) -> None:
    pairs = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE {table} SET {pairs} WHERE id = ?", [*values.values(), row_id])
