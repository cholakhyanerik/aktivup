"""Простая защита от спама и перебора паролей.

Счётчики лежат в базе: в Cloudflare сайт засыпает через минуту-другую без посетителей, и всё, что было
в памяти, пропадает. С ними пропал бы и запрет, а разбудить сайт может кто угодно.
"""

import hmac
import sqlite3
import time
from ipaddress import ip_address

from flask import abort, current_app, request

from . import db


def visitor(address: str) -> dict[str, int]:
    """Кого считаем и во сколько раз больше ему можно.

    В IPv6 у посетителя целая сеть /64, и адрес внутри неё можно менять на каждый запрос. А хостинг даёт
    сразу /48, это 65 тысяч таких сетей: её считаем тоже, но мягче, у мобильной связи в ней много людей.
    """
    try:
        ip = ip_address(address)
    except ValueError:
        return {address: 1}
    if ip.version == 4 or ip.ipv4_mapped:
        return {address: 1}
    return {ip.packed[:8].hex(): 1, ip.packed[:6].hex(): 10}


def mark(action: str, who: str) -> str:
    """Отпечаток вместо адреса: адреса людей в базе и её копиях не нужны."""
    return hmac.digest(current_app.secret_key.encode(), f"{action} {who}".encode(), "sha256").hex()[:32]


def check(action: str, limit: int, seconds: int) -> None:
    """Не больше limit действий за seconds от одного посетителя, иначе ошибка 429."""
    if current_app.testing:
        return
    people = visitor(request.remote_addr or "")
    try:
        if not all(counted(mark(action, who), limit * times, seconds) for who, times in people.items()):
            abort(429)
    except sqlite3.OperationalError as error:
        if not getattr(error, "sqlite_errorname", "").startswith("SQLITE_READONLY"):
            raise
        # диск сломался и стал только для чтения: клубу именно сейчас нужны телефоны людей
        current_app.logger.error("Попытки входа не считаются: %s", error)


def counted(mark: str, limit: int, seconds: int) -> bool:
    conn, now = db.get(), int(time.time())
    conn.execute("DELETE FROM attempts WHERE until <= ?", (now,))
    query = """INSERT INTO attempts (mark, hits, until) VALUES (?, 1, ?)
               ON CONFLICT (mark) DO UPDATE SET hits = hits + 1 WHERE hits < ? RETURNING hits"""
    return bool(conn.execute(query, (mark, now + seconds, limit)).fetchone())
