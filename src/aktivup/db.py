"""SQLite: соединение на время запроса, схема и контакты нового сайта."""

import sqlite3
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from flask import Flask, current_app, g

HERE = Path(__file__).parent
# Новый сайт пустой: походы, фото и новости клуб добавляет сам. Без контактов не работали бы кнопки чатов
CONTACTS = {"whatsapp": "37494807615", "instagram": "aktivup_hiking_club", "payment": ""}

# До 0.13.0 новый сайт создавался с примерами походов. Это отпечатки их записей, см. drop_samples()
SAMPLES = {
    "544a4d899e17dbb2",
    "3ea340070ba5c906",
    "31f1142bce06f914",
    "d56932cba792ef88",
    "2077da9dbc6b9a90",
    "2664be11b5e6f2af",
    "cef6490ceef26a96",
    "495a499f57234e5b",
    "4884516b7e7810b8",
}
SAMPLE_FIELDS = """id, name_hy, name_ru, name_en, short_hy, short_ru, short_en, country, country_other, kind,
    date_from, date_to, height, price, capacity, held, meet, plan, image, peak_x, peak_y, hidden, author_id"""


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
        # пишем, только если чего-то нет: с базой «только для чтения» сайт тоже должен запуститься
        if CONTACTS.keys() - {row["key"] for row in conn.execute("SELECT key FROM settings")}:
            conn.executemany("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", CONTACTS.items())
    finally:
        conn.close()


def migrate(conn: sqlite3.Connection) -> None:
    """Создаёт таблицы или дополняет базу прошлой версии сайта. Данные клуба не трогает."""
    conn.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(trips)")}
    if "author_id" not in columns:
        conn.execute("ALTER TABLE trips ADD COLUMN author_id INTEGER REFERENCES helpers (id)")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version < 1:
        conn.execute("VACUUM")  # до secure_delete удалённые имена оставались в файле, один раз вычищаем
    if version < 4:
        upgrade_trips(conn)


def upgrade_trips(conn: sqlite3.Connection) -> None:
    """Один раз приводит походы прошлых версий к нынешнему виду.

    Примеры убираем, место горы на рисунке вершин сайт считает сам, у похода есть свой список вещей.
    """
    conn.execute("BEGIN IMMEDIATE")
    # уже под замком: пока мы его ждали, базу мог обновить другой процесс
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(trips)")}
    if "peak_x" in columns:
        if version < 2:  # в 0.14.0 примеры уже убраны, и всё, что там осталось, нужно клубу
            drop_samples(conn)
        conn.execute("ALTER TABLE trips ADD COLUMN peak INTEGER NOT NULL DEFAULT 0")
        conn.execute("UPDATE trips SET peak = 1 WHERE peak_x IS NOT NULL")
        for column in ("peak_x", "peak_y", "short_hy", "short_ru", "short_en"):  # их ставили только примеры
            conn.execute(f"ALTER TABLE trips DROP COLUMN {column}")
    if "pack" not in columns:
        conn.execute("ALTER TABLE trips ADD COLUMN pack TEXT NOT NULL DEFAULT ''")
    conn.execute("PRAGMA user_version = 4")
    conn.execute("COMMIT")


def drop_samples(conn: sqlite3.Connection) -> None:
    """Убирает примеры прошлых версий.

    Совпасть должно каждое поле: поход, который клуб хоть немного изменил, уже не пример. Поход с заявкой
    тоже остаётся. Своих рисунков у примеров больше нет, оставшиеся получают рисунок по типу похода.
    """
    free = "NOT EXISTS (SELECT 1 FROM bookings WHERE trip_id = trips.id)"
    for row in conn.execute(f"SELECT {SAMPLE_FIELDS} FROM trips WHERE {free}").fetchall():
        if sha256(repr(tuple(row)).encode()).hexdigest()[:16] in SAMPLES:
            conn.execute("DELETE FROM trips WHERE id = ?", (row["id"],))
    conn.execute("""UPDATE trips SET image = CASE kind WHEN 'trek' THEN 'img/trip-annapurna.svg'
                    WHEN 'climb' THEN 'img/trip-kackar.svg' ELSE 'img/trip-weekly.svg' END
                    WHERE image LIKE 'img/trip-%'""")
    conn.execute("DELETE FROM photos WHERE file IN ('img/lake.jpg', 'img/sunset.jpg')")


# Имена таблиц и колонок в этих двух функциях приходят только из кода, не от пользователя.
def insert(conn: sqlite3.Connection, table: str, values: dict) -> int:
    columns, marks = ", ".join(values), ", ".join("?" * len(values))
    return conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", [*values.values()]).lastrowid


def update(conn: sqlite3.Connection, table: str, row_id, values: dict) -> None:
    pairs = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE {table} SET {pairs} WHERE id = ?", [*values.values(), row_id])
