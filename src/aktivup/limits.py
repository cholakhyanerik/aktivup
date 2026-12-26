"""Простая защита от спама и перебора паролей. Счётчики живут в памяти процесса."""

import time
from collections import defaultdict, deque

from flask import abort, current_app, request

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def check(action: str, limit: int, seconds: int) -> None:
    """Не больше limit действий за seconds с одного адреса, иначе ошибка 429."""
    if current_app.testing:
        return
    now, hits = time.monotonic(), _hits[action, request.remote_addr or ""]
    while hits and hits[0] <= now - seconds:
        hits.popleft()
    if len(hits) >= limit:
        abort(429)
    hits.append(now)
