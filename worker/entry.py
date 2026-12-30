"""Сайт в Cloudflare Workers: один Durable Object, в нём Flask и база. Файлы из static/ отдаёт сам Cloudflare.

Объект на весь сайт один и выполняет запросы по очереди, как один процесс waitress на сервере.
Запуск: uv run --directory worker pywrangler dev. Подробности: .claude/rules/deploy.md, раздел Workers.
"""

import hashlib
import os
import re

from pyodide.ffi import JsException
from workers import DurableObject, WorkerEntrypoint, import_from_javascript, wsgi

from aktivup import create_app, store
from aktivup.durable import Database

PASSWORD_HASH = re.compile(r"scrypt:\d+:\d+:\d+\$\w+\$[0-9a-f]{128}")  # так его пишет werkzeug
MAX_BODY = 1024 * 1024  # форма лежит в памяти целиком, а всей памяти 128 МБ. Для фото (AKT-60) этого мало


def add_scrypt() -> None:
    """В этом Python нет hashlib.scrypt, без него werkzeug не проверит пароль."""
    module = import_from_javascript("aktivup/scrypt.mjs")

    def scrypt(password: bytes, *, salt: bytes, n: int, r: int, p: int, maxmem: int) -> bytes:
        return bytes.fromhex(module.scrypt(password.decode(), salt.decode(), n, r, p, maxmem))

    hashlib.scrypt = scrypt


def with_address(app, address: str):
    """По адресу посетителя считает limits.py. X-Forwarded-* здесь может прислать кто угодно, их убираем."""

    def wrapper(environ, start_response):
        for name in [name for name in environ if name.startswith("HTTP_X_FORWARDED_")]:
            del environ[name]
        environ["REMOTE_ADDR"] = address
        return app(environ, start_response)

    return wrapper


class Site(DurableObject):
    def __init__(self, ctx, env):
        super().__init__(ctx, env)
        add_scrypt()
        for name in ("AKTIVUP_DEMO", "AKTIVUP_PROXY"):
            os.environ[name] = getattr(env, name)
        self.app = create_app(
            {
                "DATA_DIR": "/tmp/aktivup",  # память, пропадает при каждом запуске: всё важное лежит в базе
                "DATABASE": Database(self.ctx.storage, JsException),
                "SECRET_KEY": env.AKTIVUP_SECRET_KEY,
                "MAX_CONTENT_LENGTH": MAX_BODY,
            }
        )
        self.set_password(env.AKTIVUP_PASSWORD_HASH)

    def set_password(self, password_hash: str) -> None:
        """Командной строки здесь нет: пароль клуба меняют вместе с секретом Worker."""
        with self.app.app_context():
            if not PASSWORD_HASH.fullmatch(password_hash):
                # прежний пароль не оставляем: его могли менять из-за утечки
                self.app.logger.error("AKTIVUP_PASSWORD_HASH не похож на отпечаток пароля, вход клуба закрыт")
                password_hash = ""
            if store.settings().get("password") != password_hash:
                store.set_setting("password", password_hash)

    async def fetch(self, request):
        # Форму читаем до Flask: во время чтения могут пройти другие запросы, а между проверкой мест
        # и записью заявки их быть не должно. Слишком большую не читаем: Flask увидит размер и ответит 413.
        size = int(request.headers.get("Content-Length") or 0)
        body = await request.bytes() if 0 < size <= MAX_BODY else b""
        # только из самого запроса: в environ туда же попал бы и CF_Connecting_IP, который пришлёт посетитель
        address = request.headers.get("CF-Connecting-IP") or ""
        return wsgi.process_request(with_address(self.app, address), request, self.env, body)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        return await self.env.SITE.getByName("aktivup").fetch(request)
