"""База сайта: файл SQLite на сервере или Durable Object в Cloudflare. Схема и контакты нового сайта."""

import hashlib
import sqlite3
from functools import partial, wraps
from pathlib import Path

from flask import Flask, current_app, g

from . import durable

HERE = Path(__file__).parent
VERSION = 7  # номер нынешней схемы, см. migrate()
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


class File(sqlite3.Connection):
    """База в файле. durable.Database умеет то же самое, поэтому остальному сайту всё равно, где данные."""

    def atomic(self, work):
        """Вызывает work и пишет всё или ничего. IMMEDIATE не даёт двум заявкам занять одно место."""
        self.execute("BEGIN IMMEDIATE")
        try:
            result = work()
        except BaseException:
            self.execute("ROLLBACK")
            raise
        self.execute("COMMIT")
        return result

    def probe(self, query: str) -> None:
        self.execute(
            "PRAGMA busy_timeout = 1000"
        )  # иначе у занятой базы четыре проверки заняли бы все потоки
        self.execute(query)

    def compact(self) -> None:
        """Собирает файл заново, чтобы в нём не осталось стёртого.

        Одного secure_delete мало: когда из-за удаления или длинной правки SQLite переносит записи между
        страницами, прежняя копия записи иногда остаётся в пустой части страницы.
        """
        self.execute("VACUUM")


type Connection = File | durable.Database


def connect(database: Path | durable.Database) -> Connection:
    if isinstance(database, durable.Database):
        return database
    # isolation_level=None: транзакции открываем сами, см. atomic()
    conn = sqlite3.connect(database, isolation_level=None, timeout=10, factory=File)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA secure_delete = ON")  # иначе удалённые имена остаются в файле базы, см. compact()
    return conn


def get() -> Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def atomic(function):
    """Всё, что пишет функция, сохраняется целиком или никак.

    Декоратор, а не with: Durable Object открывает транзакцию, только если дать ему функцию.
    """

    @wraps(function)
    def wrapper(*args, **kwargs):
        return get().atomic(partial(function, *args, **kwargs))

    return wrapper


def probe() -> None:
    """Ошибка, если в базу нельзя писать. Сама ничего не меняет.

    Именно UPDATE: для файла «только чтение» BEGIN IMMEDIATE молча открывает чтение и ошибки не даёт.
    """
    get().probe("UPDATE bookings SET paid = paid WHERE id = -1")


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
            for contact in CONTACTS.items():
                conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", contact)
    finally:
        conn.close()


def migrate(conn: Connection) -> None:
    """Создаёт таблицы или дополняет базу прошлой версии сайта. Данные клуба не трогает."""
    new = not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'trips'").fetchone()
    conn.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    if new or version(conn) < VERSION:
        if not new:
            upgrade(conn)
        conn.execute("INSERT OR REPLACE INTO schema_version (id, version) VALUES (1, ?)", (VERSION,))


def version(conn: Connection) -> int:
    row = conn.execute("SELECT version FROM schema_version").fetchone()
    # до 0.17.0 номер лежал в заголовке файла. В Cloudflare эта PRAGMA запрещена, но и старых баз там нет
    return row["version"] if row else conn.execute("PRAGMA user_version").fetchone()[0]


def upgrade(conn: Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(trips)")}
    if "author_id" not in columns:
        conn.execute("ALTER TABLE trips ADD COLUMN author_id INTEGER REFERENCES helpers (id)")
    old = version(conn)
    if old < 4:
        conn.atomic(partial(upgrade_trips, conn))
    if old < 6:
        conn.atomic(partial(hide_secrets, conn))
        conn.compact()  # здесь же из файла уходят имена, которые прошлые версии стёрли не до конца
    if old < 7:
        conn.atomic(partial(add_letters, conn))


def upgrade_trips(conn: File) -> None:
    """Один раз приводит походы прошлых версий к нынешнему виду.

    Примеры убираем, место горы на рисунке вершин сайт считает сам, у похода есть свой список вещей.
    """
    # уже под замком: пока мы его ждали, базу мог обновить другой процесс
    old = version(conn)
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(trips)")}
    if "peak_x" in columns:
        if old < 2:  # в 0.14.0 примеры уже убраны, и всё, что там осталось, нужно клубу
            drop_samples(conn)
        conn.execute("ALTER TABLE trips ADD COLUMN peak INTEGER NOT NULL DEFAULT 0")
        conn.execute("UPDATE trips SET peak = 1 WHERE peak_x IS NOT NULL")
        for column in ("peak_x", "peak_y", "short_hy", "short_ru", "short_en"):  # их ставили только примеры
            conn.execute(f"ALTER TABLE trips DROP COLUMN {column}")
    if "pack" not in columns:
        conn.execute("ALTER TABLE trips ADD COLUMN pack TEXT NOT NULL DEFAULT ''")
    conn.execute("PRAGMA user_version = 4")


def hide_secrets(conn: Connection) -> None:
    """Один раз заменяет секреты личных ссылок отпечатками, а отпечатки кодов стойкими.

    Сами ссылки и коды у людей работают дальше.
    """
    if "token" in {row["name"] for row in conn.execute("PRAGMA table_info(bookings)")}:
        conn.execute("ALTER TABLE bookings RENAME COLUMN token TO token_hash")
        for row in conn.execute("SELECT id, token_hash FROM bookings").fetchall():
            update(conn, "bookings", row["id"], {"token_hash": digest(row["token_hash"])})
        for row in conn.execute("SELECT id, code_hash FROM helpers WHERE code_hash IS NOT NULL").fetchall():
            update(conn, "helpers", row["id"], {"code_hash": slow_digest(row["code_hash"])})


def add_letters(conn: Connection) -> None:
    """Письма о заявках и последний вход помощника. О заявках, которые уже есть, писать не надо."""
    for table, column, kind in (
        ("bookings", "told", "INTEGER NOT NULL DEFAULT 1"),
        ("helpers", "last_login", "TEXT"),
    ):
        if column not in {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


def drop_samples(conn: File) -> None:
    """Убирает примеры прошлых версий.

    Совпасть должно каждое поле: поход, который клуб хоть немного изменил, уже не пример. Поход с заявкой
    тоже остаётся. Своих рисунков у примеров больше нет, оставшиеся получают рисунок по типу похода.
    """
    free = "NOT EXISTS (SELECT 1 FROM bookings WHERE trip_id = trips.id)"
    for row in conn.execute(f"SELECT {SAMPLE_FIELDS} FROM trips WHERE {free}").fetchall():
        if hashlib.sha256(repr(tuple(row)).encode()).hexdigest()[:16] in SAMPLES:
            conn.execute("DELETE FROM trips WHERE id = ?", (row["id"],))
    conn.execute("""UPDATE trips SET image = CASE kind WHEN 'trek' THEN 'img/trip-annapurna.svg'
                    WHEN 'climb' THEN 'img/trip-kackar.svg' ELSE 'img/trip-weekly.svg' END
                    WHERE image LIKE 'img/trip-%'""")
    conn.execute("DELETE FROM photos WHERE file IN ('img/lake.jpg', 'img/sunset.jpg')")


def digest(secret: str) -> str:
    """Что база помнит вместо секрета ссылки. Он случайный и длинный: перебрать его и для SHA-256 нельзя."""
    return hashlib.sha256(secret.encode()).hexdigest()


def slow_digest(mark: str) -> str:
    """Стойкий отпечаток для кода помощника. Код короткий, его вводят руками: SHA-256 перебрали бы за дни.

    Соль у всех одна, потому что помощника ищем по коду. Внутри прежний SHA-256: так старые базы
    обновляются, не зная самих кодов.
    """
    return hashlib.scrypt(mark.encode(), salt=b"aktivup-helper", n=2**14, r=8, p=1, maxmem=2**26).hex()


# Имена таблиц и колонок в этих двух функциях приходят только из кода, не от пользователя.
def insert(conn: Connection, table: str, values: dict) -> int:
    columns, marks = ", ".join(values), ", ".join("?" * len(values))
    query = f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING rowid"
    return conn.execute(query, [*values.values()]).fetchone()[0]


def update(conn: Connection, table: str, row_id, values: dict) -> None:
    pairs = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE {table} SET {pairs} WHERE id = ?", [*values.values(), row_id])
