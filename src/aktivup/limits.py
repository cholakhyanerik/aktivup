"""Простая защита от спама и перебора паролей. Счётчики живут в памяти процесса."""

import time
from collections import defaultdict, deque
from ipaddress import ip_address
from threading import Lock

from flask import abort, current_app, request

MANY = 1000  # с такого числа счётчиков начинаем выбрасывать устаревшие

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)  # когда каждая попытка забудется
_lock = Lock()  # waitress отвечает из нескольких потоков


def visitor(address: str) -> str:
    """В IPv6 у посетителя целая сеть /64, и адрес внутри неё можно менять на каждый запрос."""
    try:
        ip = ip_address(address)
    except ValueError:
        return address
    return address if ip.version == 4 or ip.ipv4_mapped else ip.packed[:8].hex()


def check(action: str, limit: int, seconds: int) -> None:
    """Не больше limit действий за seconds от одного посетителя, иначе ошибка 429."""
    if current_app.testing:
        return
    now = time.monotonic()
    with _lock:
        if len(_hits) >= MANY:
            for key in [key for key, hits in _hits.items() if hits[-1] <= now]:
                del _hits[key]
        hits = _hits[action, visitor(request.remote_addr or "")]
        while hits and hits[0] <= now:
            hits.popleft()
        if len(hits) >= limit:
            abort(429)
        hits.append(now + seconds)
