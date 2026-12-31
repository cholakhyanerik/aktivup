"""Походы, заявки, новости, фото и настройки. Все правила про места и очередь здесь."""

import base64
import hmac
import secrets
from datetime import UTC, date, datetime, timedelta, timezone

from flask import current_app, g

from . import db, i18n

YEREVAN = timezone(timedelta(hours=4))  # в Армении нет летнего времени
ACTIVE = ("new", "ok")  # эти заявки занимают места
MAX_SEATS = 6
NEWS_PAGE = 12  # новостей на одной странице
KEEP_DAYS = range(1, 3651)
KEEP_DEFAULT = 2  # так решил клуб; другое число или пустое поле он ставит в настройках
WEEK = 7  # на еженедельный поход записываются заранее: столько ждём, прежде чем считать срок
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # без похожих 0/O, 1/I/L
STORY = {
    "title": "cH",
    "lead": "cP1",
    "text": "cP2",
}  # рассказ о клубе: поле и обычный текст


class NotEnoughSeats(Exception):
    def __init__(self, free: int):
        super().__init__(free)
        self.free = free


def today() -> date:
    return datetime.now(UTC).astimezone(YEREVAN).date()


def sign(purpose: str, value: str) -> bytes:
    """Подпись ключом сайта. В базе и её копиях ключа нет, поэтому с ними одними подпись не повторить."""
    return hmac.digest(current_app.secret_key.encode(), f"{purpose} {value}".encode(), "sha256")


# ---------- настройки ----------
def settings() -> dict:
    if "settings" not in g:
        g.settings = {row["key"]: row["value"] for row in db.get().execute("SELECT key, value FROM settings")}
    return g.settings


def set_setting(key: str, value: str, conn: db.Connection | None = None) -> None:
    (conn or db.get()).execute(
        "INSERT INTO settings (key, value) VALUES (?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    g.pop("settings", None)


def keep_days() -> int | None:
    """Через сколько дней после похода стирать имена и телефоны. None: клуб выбрал не стирать."""
    return int(settings().get("keep_days", KEEP_DEFAULT) or 0) or None


def kept_days(trip: dict) -> int | None:
    """Тот же срок для текста в форме. У похода без даты он идёт от заявки, поэтому на неделю длиннее."""
    days = keep_days()
    return days if not days or trip["date_from"] else days + WEEK


# ---------- рассказ о клубе ----------
def story() -> dict:
    """Рассказ о клубе для главной. Пока клуб его не менял, это обычный текст сайта и нет своего фото."""
    saved = settings()
    usual = {f"{field}_{lang}": i18n.texts(lang)[key] for field, key in STORY.items() for lang in i18n.LANGS}
    return {field: saved.get(f"story_{field}", value) for field, value in (usual | {"image": ""}).items()}


@db.atomic
def save_story(old: dict, values: dict) -> str | None:
    """Возвращает файл прежнего фото, если его пора удалить.

    Пишем только то, что изменили: нетронутое мог поменять кто-то ещё, а обычный текст остаётся за сайтом.
    """
    g.pop("settings", None)  # прежнее фото узнаём внутри транзакции: его мог сменить кто-то ещё
    before = settings().get("story_image", "")
    for field, value in values.items():
        if value != old[field]:
            set_setting(f"story_{field}", value)
    return unused(before)


# ---------- походы ----------
TRIPS = """
SELECT trips.*,
       COALESCE(SUM(CASE WHEN b.status IN ('new', 'ok') THEN b.seats END), 0) AS booked,
       COALESCE(SUM(CASE WHEN b.status = 'wait' THEN b.seats END), 0) AS waiting,
       COALESCE(SUM(CASE WHEN b.status = 'ok' AND b.paid THEN b.seats END), 0) AS paid_seats,
       COUNT(b.id) AS requests,
       (SELECT name FROM helpers WHERE helpers.id = trips.author_id) AS author
FROM trips LEFT JOIN bookings b ON b.trip_id = trips.id
{where}
GROUP BY trips.id
ORDER BY trips.date_from IS NOT NULL, trips.date_from, trips.id
"""


def _trip(row) -> dict:
    trip = dict(row)
    trip["taken"] = trip["held"] + trip["booked"]
    trip["free"] = None if trip["capacity"] is None else max(0, trip["capacity"] - trip["taken"])
    trip["full"] = trip["free"] == 0
    trip["past"] = bool(trip["date_from"]) and (trip["date_to"] or trip["date_from"]) < today().isoformat()
    trip["open"] = not trip["past"] and not trip["hidden"]
    return trip


def trips() -> list[dict]:
    return [_trip(row) for row in db.get().execute(TRIPS.format(where=""))]


def open_trips() -> list[dict]:
    return [trip for trip in trips() if trip["open"]]


def trip(trip_id: str) -> dict | None:
    row = db.get().execute(TRIPS.format(where="WHERE trips.id = ?"), (trip_id,)).fetchone()
    return _trip(row) if row else None


def trips_by(helper_id: int) -> list[dict]:
    """Ивенты помощника: сначала будущие, потом прошедшие."""
    rows = db.get().execute(TRIPS.format(where="WHERE trips.author_id = ?"), (helper_id,))
    return sorted(map(_trip, rows), key=lambda item: item["past"])


@db.atomic
def _save(table: str, old: dict | None, values: dict) -> str | None:
    """Новая запись, если old нет, иначе правка. Возвращает файл фото, который пора удалить.

    Пока человек правил, запись могли изменить или удалить. Поэтому нетронутое фото не пишем
    обратно, а прежний файл узнаём в той же транзакции: иначе запись осталась бы без фото.
    """
    conn = db.get()
    if not old:
        db.insert(conn, table, {"id": secrets.token_hex(4), **values})
        return None
    if values["image"] == old["image"]:
        values = {key: value for key, value in values.items() if key != "image"}
    row = conn.execute(f"SELECT image FROM {table} WHERE id = ?", (old["id"],)).fetchone()
    db.update(conn, table, old["id"], values)
    return unused(row["image"] if row else values.get("image", ""))


def save_trip(old: dict | None, values: dict) -> str | None:
    return _save("trips", old, values)


def delete_trip(trip_id: str) -> str | None:
    """Возвращает картинку похода. None: на поход есть заявки, его не удаляем, чтобы не потерять людей."""
    query = """DELETE FROM trips WHERE id = ? AND NOT EXISTS (SELECT 1 FROM bookings WHERE trip_id = trips.id)
               RETURNING image"""
    row = db.get().execute(query, (trip_id,)).fetchone()
    return row["image"] if row else None


# ---------- помощники ----------
def clean_code(code: str) -> str:
    """Код можно ввести с дефисами, пробелами и маленькими буквами."""
    return "".join(ch for ch in code.upper() if ch in CODE_LETTERS)


def _code_hash(code: str) -> str:
    return db.slow_digest(db.digest(clean_code(code)))


def _new_code() -> str:
    return "-".join("".join(secrets.choice(CODE_LETTERS) for _ in range(4)) for _ in range(3))


def helpers() -> list[dict]:
    query = """SELECT id, name, last_login, code_hash IS NOT NULL AS active,
                      (SELECT COUNT(*) FROM trips WHERE author_id = helpers.id) AS events,
                      (SELECT COUNT(*) FROM news WHERE author_id = helpers.id) AS news
               FROM helpers ORDER BY active DESC, name"""
    return [dict(row) for row in db.get().execute(query)]


def helper(row_id: int) -> dict | None:
    row = db.get().execute("SELECT id, name, code_hash FROM helpers WHERE id = ?", (row_id,)).fetchone()
    return dict(row) if row else None


def helper_by_code(code: str) -> dict | None:
    query = "SELECT id, name, code_hash FROM helpers WHERE code_hash = ?"
    row = db.get().execute(query, (_code_hash(code),)).fetchone()
    return dict(row) if row else None


def helper_came(row_id: int) -> None:
    db.update(db.get(), "helpers", row_id, {"last_login": today().isoformat()})


def add_helper(name: str) -> tuple[str, str]:
    """Возвращает имя и код. Код больше нигде не хранится."""
    code = _new_code()
    db.insert(db.get(), "helpers", {"name": name, "code_hash": _code_hash(code)})
    return name, code


def renew_helper(row_id: int) -> str:
    code = _new_code()
    db.update(db.get(), "helpers", row_id, {"code_hash": _code_hash(code)})
    return code


def close_helper(row_id: int) -> None:
    db.update(db.get(), "helpers", row_id, {"code_hash": None})


# ---------- заявки ----------
def request_token(code: str) -> str:
    """Секрет в личной ссылке посетителя. Нигде не лежит: по коду заявки его может посчитать только сайт.

    База хранит его отпечаток, поэтому ссылка работает и после смены ключа. До 0.19.0 секрет был случайным.
    """
    return base64.urlsafe_b64encode(sign("request", code)[:18]).decode()


@db.atomic
def book(trip_id: str, *, name: str, phone: str, seats: int, first_time: bool, channel: str = "") -> dict:
    """Новая заявка. Места есть: держим их до ответа клуба. Мест нет: ставим в очередь."""
    free = trip(trip_id)["free"]
    if free and seats > free:
        raise NotEnoughSeats(free)
    code = "AU-" + "".join(secrets.choice(CODE_LETTERS) for _ in range(5))
    row_id = db.insert(
        db.get(),
        "bookings",
        {
            "code": code,
            "token_hash": db.digest(request_token(code)),
            "trip_id": trip_id,
            "name": name,
            "phone": phone,
            "seats": seats,
            "first_time": first_time,
            "status": "wait" if free == 0 else "new",
            "channel": channel,
            "told": not channel,  # заявку, которую добавил сам клуб, он и так знает
        },
    )
    return booking(row_id)


def booking(row_id: int) -> dict | None:
    row = db.get().execute("SELECT * FROM bookings WHERE id = ?", (row_id,)).fetchone()
    return dict(row) if row else None


def booking_by_token(token: str) -> dict | None:
    row = db.get().execute("SELECT * FROM bookings WHERE token_hash = ?", (db.digest(token),)).fetchone()
    return dict(row) if row else None


def bookings_by_codes(codes: list[str]) -> list[dict]:
    """Заявки с этими кодами и названия их походов."""
    if not codes:
        return []
    query = f"""SELECT code, seats, status, name_hy, name_ru, name_en
                FROM bookings JOIN trips ON trips.id = trip_id
                WHERE code IN ({", ".join("?" * len(codes))}) ORDER BY bookings.id"""
    return [dict(row) for row in db.get().execute(query, codes)]


def bookings(trip_id: str | None = None) -> list[dict]:
    query, args = "SELECT * FROM bookings", ()
    if trip_id:
        query, args = query + " WHERE trip_id = ?", (trip_id,)
    return [dict(row) for row in db.get().execute(query + " ORDER BY id", args)]


def participants(trip_id: str) -> list[dict]:
    """Кто едет: держит место, и имя ещё не стёрто."""
    return [item for item in bookings(trip_id) if item["status"] in ACTIVE and item["phone"]]


@db.atomic
def set_status(row_id: int, status: str, *, told: bool = True) -> None:
    """Меняет статус. Из очереди или отмены в активные переводит, только если хватает мест.

    told=False: это сделал сам посетитель, и клуб об этом ещё не знает.
    """
    item = booking(row_id)
    if not item["phone"] and (status == "wait" or item["status"] not in ACTIVE):
        return  # данные стёрты, пока страница клуба была открыта: место отдать некому
    if status in ACTIVE and item["status"] not in ACTIVE:
        free = trip(item["trip_id"])["free"]
        if free is not None and item["seats"] > free:
            raise NotEnoughSeats(free)
    db.update(db.get(), "bookings", row_id, {"status": status, "told": told})


def set_paid(row_id: int, paid: bool) -> None:
    db.update(db.get(), "bookings", row_id, {"paid": paid})


def delete_booking(row_id: int) -> None:
    db.get().execute("DELETE FROM bookings WHERE id = ?", (row_id,))
    db.get().compact()  # соседние записи сдвинулись, и копия имени могла остаться в пустой части файла


# Срок идёт от конца похода, но не раньше самой заявки: в годе может быть опечатка. У похода без даты
# он идёт через неделю после заявки, иначе телефон стёрся бы до самого похода. created_at в UTC,
# поэтому +4 часа до Еревана.
EXPIRED = f"""
WHERE phone != '' AND ? >= MAX(
    date(created_at, '+4 hours'),
    (SELECT COALESCE(date_to, date_from, date(bookings.created_at, '+4 hours', '+{WEEK} days'))
     FROM trips WHERE trips.id = bookings.trip_id))
"""


def forget(conn: db.Connection, days: int) -> None:
    """Стирает имена и телефоны, срок которых вышел. Сами заявки остаются: по ним считаются места.

    Человеку без телефона место уже не предложить, поэтому из очереди он выходит.
    """
    last = ((today() - timedelta(days=days)).isoformat(),)
    # сначала смотрим: запись нужна редко, а базу, занятую или только для чтения, она бы остановила
    if conn.execute(f"SELECT 1 FROM bookings {EXPIRED}", last).fetchone():
        status = "CASE status WHEN 'wait' THEN 'off' ELSE status END"
        conn.execute(f"UPDATE bookings SET name = '', phone = '', status = {status} {EXPIRED}", last)


def forget_old() -> None:
    if days := keep_days():
        forget(db.get(), days)


def queue_position(item: dict) -> int:
    query = "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'wait' AND id <= ?"
    return db.get().execute(query, (item["trip_id"], item["id"])).fetchone()[0]


def next_in_queue(current: dict, items: list[dict]) -> dict | None:
    """Первый в очереди, кому хватает свободных мест."""
    free = current["free"]
    fits = (item for item in items if item["status"] == "wait" and (free is None or item["seats"] <= free))
    return next(fits, None)


# ---------- письма клубу ----------
# told = 0: посетитель записался или отменил заявку, а письмо об этом ещё не ушло. Стёртых не считаем
UNSENT = "FROM bookings JOIN trips ON trips.id = trip_id WHERE told = 0 AND phone != ''"


@db.atomic
def set_mail(address: str, link: str, lang: str) -> None:
    """Куда писать о заявках. Пусто: никуда. На новый адрес сначала уйдёт пробное письмо.

    Адрес управления и язык берём у клуба, когда он сохраняет настройку: от посетителя им нельзя верить.
    """
    old = settings().get("mail", "")
    if not old:  # писем раньше не было, и старые заявки клуб уже видел
        db.get().execute("UPDATE bookings SET told = 1 WHERE told = 0")
    if address != old:
        set_setting("mail_hello", address)
        set_setting("mail_failed", "")
    for key, value in {"mail": address, "mail_link": link, "mail_lang": lang}.items():
        set_setting(key, value)


def unsent() -> list[dict]:
    query = f"""SELECT bookings.id, code, seats, status, name_hy, name_ru, name_en, date_from, date_to
                {UNSENT} ORDER BY bookings.id LIMIT 50"""
    return [dict(row) for row in db.get().execute(query)]


def greeted(address: str) -> None:
    """Пробное письмо ушло. Если адрес за это время сменили, новому оно ещё нужно."""
    db.get().execute("UPDATE settings SET value = '' WHERE key = 'mail_hello' AND value = ?", (address,))


@db.atomic
def tell(items: list[dict]) -> None:
    """Письмо ушло. Если заявку за это время отменили, о ней напишем ещё раз."""
    for item in items:
        # по коду, а не по id: id удалённой заявки SQLite отдаёт следующей
        query = "UPDATE bookings SET told = 1 WHERE code = ? AND status = ?"
        db.get().execute(query, (item["code"], item["status"]))


def mail_result(failed: bool) -> None:
    """Запоминает, ушло ли последнее письмо: если нет, клуб увидит это в управлении."""
    if bool(settings().get("mail_failed")) != failed:
        set_setting("mail_failed", "1" if failed else "")


def mail_stuck() -> bool:
    club = settings()
    return bool(club.get("mail") and club.get("mail_failed"))


# ---------- новости ----------
# created_at в UTC, поэтому +4 часа до Еревана
NEWS = """
SELECT news.*, date(created_at, '+4 hours') AS day,
       (SELECT name FROM helpers WHERE helpers.id = news.author_id) AS author
FROM news {where}
ORDER BY created_at DESC, rowid DESC
LIMIT ? OFFSET ?
"""


def _news(where: str = "", *args, limit: int = -1, skip: int = 0) -> list[dict]:
    return [dict(row) for row in db.get().execute(NEWS.format(where=where), (*args, limit, skip))]


def open_news(page: int) -> tuple[list[dict], bool]:
    """Страница новостей для посетителей, считая с первой, и есть ли следующая."""
    found = _news("WHERE NOT hidden", limit=NEWS_PAGE + 1, skip=(page - 1) * NEWS_PAGE)
    return found[:NEWS_PAGE], len(found) > NEWS_PAGE


def latest_news() -> tuple[list[dict], bool]:
    """Три новости для главной и есть ли ещё."""
    found = _news("WHERE NOT hidden", limit=4)
    return found[:3], len(found) > 3


def open_news_ids() -> list[str]:
    return [row["id"] for row in db.get().execute("SELECT id FROM news WHERE NOT hidden")]


def all_news() -> list[dict]:
    return _news()


def news_by(helper_id: int) -> list[dict]:
    return _news("WHERE author_id = ?", helper_id)


def news_post(post_id: str) -> dict | None:
    return next(iter(_news("WHERE id = ?", post_id)), None)


def save_news(old: dict | None, values: dict) -> str | None:
    return _save("news", old, values)


def delete_news(post_id: str) -> str | None:
    """Возвращает файл фото, если он больше нигде не нужен."""
    row = db.get().execute("DELETE FROM news WHERE id = ? RETURNING image", (post_id,)).fetchone()
    return unused(row["image"]) if row else None


# ---------- фото ----------
# Все места, где база помнит файл. По этому списку удаляются лишние фото и восстанавливается копия.
FILES = """SELECT file FROM photos UNION SELECT image FROM trips UNION SELECT image FROM news
           UNION SELECT value FROM settings WHERE key = 'story_image'"""


def unused(file: str) -> str | None:
    """Возвращает файл, если он больше нигде не нужен: его пора удалить."""
    return None if db.get().execute(f"SELECT 1 FROM ({FILES}) WHERE file = ?", (file,)).fetchone() else file


# Файлы в R2, про которые ещё не решено: нужны они или их пора удалить, см. bucket.py
def loosen(file: str) -> None:
    db.get().execute("INSERT INTO loose_files (file) VALUES (?) ON CONFLICT DO NOTHING", (file,))


def loose_files() -> set[str]:
    """Только те, что ждут больше часа: остальными ещё занят чей-то запрос."""
    query = "SELECT file FROM loose_files WHERE since < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour')"
    return {row["file"] for row in db.get().execute(query)}


def settle(files: set[str]) -> None:
    for file in files:
        db.get().execute("DELETE FROM loose_files WHERE file = ?", (file,))


def photos(limit: int = -1) -> list[dict]:
    query = "SELECT * FROM photos ORDER BY position, id LIMIT ?"
    return [dict(row) for row in db.get().execute(query, (limit,))]


def add_photo(file: str) -> None:
    db.get().execute(
        "INSERT INTO photos (file, position) SELECT ?, COALESCE(MAX(position), 0) + 1 FROM photos", (file,)
    )


def save_captions(row_id: int, captions: dict) -> None:
    db.update(db.get(), "photos", row_id, captions)


def make_first(row_id: int) -> None:
    db.get().execute(
        "UPDATE photos SET position = (SELECT MIN(position) FROM photos) - 1 WHERE id = ?", (row_id,)
    )


def make_second(row_id: int) -> None:
    """Ставит фото сразу после первого. Если это и есть первое, порядок не меняется."""
    query = """UPDATE photos SET position = (SELECT MIN(position) FROM photos) - IIF(id = ?, 1, 2)
               WHERE id IN (?, (SELECT id FROM photos ORDER BY position, id LIMIT 1))"""
    db.get().execute(query, (row_id, row_id))


def delete_photo(row_id: int) -> str | None:
    """Удаляет фото из галереи и возвращает файл, если он больше нигде не нужен."""
    row = db.get().execute("DELETE FROM photos WHERE id = ? RETURNING file", (row_id,)).fetchone()
    return unused(row["file"]) if row else None
