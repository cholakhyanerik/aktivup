"""Письма клубу о новых заявках и отменах: посетитель мог и не нажать «отправить» в WhatsApp.

Отправляет их Cloudflare, на компьютере писем нет. Flask отвечает не прерываясь, поэтому письмо уходит после
него. О чём клуб ещё не знает, помнит база (bookings.told): что не ушло сейчас, уйдёт со следующей заявкой
или по будильнику. Имени и телефона в письмах нет: из чужой почты сайт не удалил бы их в обещанный срок.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from functools import partial

from flask import Flask

from . import limits, links, store

log = logging.getLogger(__name__)

type Send = Callable[[str, str, str], Awaitable]  # адрес, тема, текст

MOST = 20  # писем в час. Остальное уйдёт позже одним письмом: сотню подряд почта сочла бы спамом
PAUSE = 300  # секунд после ошибки: иначе каждый запрос к сайту пробовал бы снова


class Letters:
    def __init__(self, app: Flask, send: Send, failure: type[Exception] | tuple[type[Exception], ...]):
        """failure: чем почта сообщает об ошибке."""
        self._app, self._send, self._failure = app, send, failure
        self._turn = asyncio.Lock()
        self._rest = 0.0  # до этого времени не пробуем

    async def deliver(self, *, urgent: bool = False) -> bool:
        """Отправляет всё, о чём клуб ещё не знает. False: не вышло, нужно повторить позже.

        urgent: не ждать конца паузы. Так просят будильник и клуб, когда меняет адрес.
        """
        async with self._turn:  # иначе две заявки сразу отправили бы одно письмо дважды
            if not urgent and time.monotonic() < self._rest:
                return False
            while letter := self._next():
                address, subject, text, sent = letter
                try:
                    await self._send(address, subject, text)
                except self._failure as error:
                    self._rest = time.monotonic() + PAUSE
                    log.error("Письмо клубу не ушло: %s", str(error).replace(address, "…"))
                    with self._app.app_context():
                        store.mail_result(failed=True)
                    return False
                self._rest = 0.0
                with self._app.app_context():
                    sent()
                    store.mail_result(failed=False)
            return letter is None

    def _next(self) -> tuple[str, str, str, Callable[[], None]] | bool | None:
        """Адрес, тема, текст и что потом запомнить. None: писать не о чем. False: за этот час хватит."""
        with self._app.app_context():
            club = store.settings()
            if not (address := club.get("mail")):
                return None
            lang, link = club["mail_lang"], club["mail_link"]
            if club["mail_hello"]:
                return address, *links.hello_letter(link, lang), partial(store.greeted, address)
            if items := store.unsent():
                if not limits.counted(limits.mark("letters", "club"), MOST, 3600):
                    return False
                return address, *links.letter(items, link, lang), partial(store.tell, items)
        return None
