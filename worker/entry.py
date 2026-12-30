"""Сайт в Cloudflare Workers: один Durable Object, в нём Flask и база. Файлы из static/ отдаёт сам Cloudflare.

Объект на весь сайт один и выполняет запросы по очереди, как один процесс waitress на сервере.
Запуск: uv run --directory worker pywrangler dev. Подробности: .claude/rules/deploy.md, раздел Workers.
"""

import asyncio
import hashlib
import os
import re
import time
from datetime import datetime, timedelta
from datetime import time as clock
from urllib.parse import urlsplit

import js
from pyodide.ffi import JsException, create_proxy
from workers import (
    Blob,
    DurableObject,
    File,
    FormData,
    Response,
    WorkerEntrypoint,
    import_from_javascript,
    wsgi,
)

from aktivup import HEADERS, YEAR, create_app, store
from aktivup.bucket import Photos
from aktivup.durable import Database
from aktivup.images import FILE, MAX_PHOTOS
from aktivup.letters import Letters
from aktivup.views import admin, events

PASSWORD_HASH = re.compile(r"scrypt:\d+:\d+:\d+\$\w+\$[0-9a-f]{128}")  # так его пишет werkzeug
# Форма лежит в памяти целиком, а всей памяти 128 МБ
MAX_FORM = 64 * 1024  # без фото: в таких формах только имя, телефон или пароль
MAX_UPLOAD = 25 * 1024 * 1024  # с фото, от клуба и помощников. Одно фото Images берёт до 20 МБ
MAX_READING = 32 * 1024 * 1024  # все фото, которые приходят одновременно
PATIENCE = 15  # секунд: столько ждём маленькую форму, ненужную форму или очередь за другим фото
HOUR = 3600 * 1000  # миллисекунд: через столько повторяем то, что не удалось
SLOW = 300  # секунд на форму с фото: в горах связь медленная, но пропавший телефон не должен мешать другим
TOO_BIG = b"", {"CONTENT_LENGTH": str(MAX_UPLOAD + 1)}, []  # Flask увидит размер и ответит 413


def add_scrypt() -> None:
    """В этом Python нет hashlib.scrypt, без него werkzeug не проверит пароль."""
    module = import_from_javascript("aktivup/scrypt.mjs")

    def scrypt(password: bytes, *, salt: bytes, n: int, r: int, p: int, maxmem: int) -> bytes:
        return bytes.fromhex(module.scrypt(password.decode(), salt.decode(), n, r, p, maxmem))

    hashlib.scrypt = scrypt


async def in_time(work, seconds: int):
    """Результат работы. None: не вышло, человек ушёл или тянет время."""
    task = asyncio.ensure_future(work)
    task.add_done_callback(lambda done: done.exception())  # иначе ошибка попадёт в журнал как забытая
    await asyncio.wait([task], timeout=seconds)
    return task.result() if task.done() and not task.exception() else None


async def skip(request) -> None:
    """Дочитывает форму, которая сайту не нужна, ничего не запоминая.

    Если ответить раньше, связь обрывается, и человек не увидит, что фото слишком большое.
    """
    await in_time(request.body.pipeTo(js.WritableStream.new()), PATIENCE)


def prepared(app, changes: dict[str, str]):
    """Flask с поправками к environ. X-Forwarded-* здесь может прислать кто угодно, их убираем."""

    def wrapper(environ, start_response):
        for name in [name for name in environ if name.startswith("HTTP_X_FORWARDED_")]:
            del environ[name]
        return app(environ | changes, start_response)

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
                "MAX_CONTENT_LENGTH": MAX_UPLOAD,
            }
        )
        self.photos = Photos(self.app, env.PHOTOS, self.shrink, JsException)
        self.app.config["PHOTOS"] = self.photos
        self.app.config["LETTERS"] = self.letters = Letters(self.app, self.send, (JsException, TimeoutError))
        self.reading = 0  # сколько байт форм с фото сейчас в памяти
        self.scheduled = False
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

    async def shrink(self, photo, side: int, quality: int) -> bytes:
        """Поворот из EXIF Images учитывает сам, увеличивать маленькое фото scale-down не станет."""
        stream = (photo if isinstance(photo, Blob) else Blob(photo)).js_object.stream()
        picture = self.env.IMAGES.input(stream).transform(
            {"width": side, "height": side, "fit": "scale-down"}
        )
        answer = await picture.output({"format": "image/jpeg", "quality": quality})
        return await answer.response().bytes()

    async def send(self, address: str, subject: str, text: str) -> None:
        post = import_from_javascript("aktivup/send.mjs")
        await asyncio.wait_for(post.send(self.env.AKTIVUP_SENDER, address, subject, text), PATIENCE)

    async def write_to_club(self, urgent: bool = False) -> None:
        """Письма о заявках. Не ушли: попробуем через час, даже если на сайт никто не зайдёт."""
        if not await self.letters.deliver(urgent=urgent):
            soon = int(time.time() * 1000) + HOUR
            if (await self.ctx.storage.getAlarm() or soon + 1) > soon:
                await self.ctx.storage.setAlarm(soon)

    def later(self, work) -> None:
        """Доделать после ответа. Саму корутину waitUntil здесь не берёт: она пропадает вместе с вызовом."""
        task = asyncio.ensure_future(work)
        proxy = create_proxy(task)
        task.add_done_callback(lambda _: proxy.destroy())
        self.ctx.waitUntil(proxy)

    # ---------- запросы ----------
    async def fetch(self, request):
        await self.schedule()
        # Форму читаем до Flask: во время чтения могут пройти другие запросы, а между проверкой мест
        # и записью заявки их быть не должно
        body, changes, photos = await self.read(request)
        # только из самого запроса: в environ туда же попал бы и CF_Connecting_IP, который пришлёт посетитель
        address = {"REMOTE_ADDR": request.headers.get("CF-Connecting-IP") or ""}
        response = wsgi.process_request(prepared(self.app, changes | address), request, self.env, body)
        await self.photos.settle(photos)
        if request.method == "POST":
            # 303: клуб вошёл, и адрес сохранён. Он сразу увидит, ушло ли пробное письмо
            if urlsplit(request.url).path == "/admin/settings/mail" and response.status == 303:
                await self.write_to_club(urgent=True)
            else:
                self.later(self.write_to_club())  # посетитель письма не ждёт
        return response

    async def read(self, request) -> tuple[bytes, dict[str, str], list[str]]:
        """Тело формы, поправки к environ и новые фото. Форму с фото берём только у тех, кто вошёл."""
        size = int(request.headers.get("Content-Length") or 0)
        if not size:
            return b"", {}, []
        nothing = b"", {"CONTENT_LENGTH": "0"}, []  # Flask вернёт такую форму со словами «обнови страницу»
        kind = (request.headers.get("Content-Type") or "").lower()
        if not kind.startswith("multipart/form-data"):
            if size > MAX_FORM:
                await skip(request)
                return TOO_BIG
            body = await in_time(request.bytes(), PATIENCE)
            return nothing if body is None else (body, {}, [])
        if not self.signed_in(request):  # или вход закрыли, пока человек заполнял форму
            await skip(request)
            return nothing
        for _ in range(PATIENCE):
            if size > MAX_UPLOAD or self.reading + size <= MAX_READING:
                break
            await asyncio.sleep(1)  # идёт другое фото, вместе им не хватит памяти
        if size > MAX_UPLOAD or self.reading + size > MAX_READING:
            await skip(request)
            return TOO_BIG
        self.reading += size
        try:
            sent = await in_time(request.form_data(), SLOW)
            return nothing if sent is None else await self.unpack(sent)
        finally:
            self.reading -= size

    def signed_in(self, request) -> bool:
        with self.app.request_context(wsgi.build_environ(request, self.env, b"")):
            return bool(admin.signed_in() or events.signed_in())

    async def unpack(self, sent: FormData) -> tuple[bytes, dict[str, str], list[str]]:
        """Кладёт фото в R2, а в форме для Flask оставляет вместо них имена файлов.

        Разбирает форму сама среда: память Python, выросшая ради одного большого фото, уже не уменьшится.
        """
        fields = [*sent.items()]
        photos = [value for _, value in fields if isinstance(value, File) and value.name]
        if len(photos) > MAX_PHOTOS:
            return TOO_BIG
        names = await asyncio.gather(*map(self.photos.accept, photos))
        form, left = FormData(), iter(names)
        for field, value in fields:
            if not isinstance(value, File):
                form.append(field, value)
            elif value.name:  # без имени: файл не выбрали
                form.append(field, File(next(left), "photo"))
        ready = Response(form)
        content_type, body = ready.headers["Content-Type"], await ready.bytes()
        return body, {"CONTENT_TYPE": content_type, "CONTENT_LENGTH": str(len(body))}, [*filter(None, names)]

    # ---------- раз в день ----------
    async def schedule(self) -> None:
        """Первый будильник. Следующие ставит alarm(), и они переживают сон и перезапуск."""
        if not self.scheduled:
            self.scheduled = True
            if await self.ctx.storage.getAlarm() is None:
                await self.ctx.storage.setAlarm(self.midnight())

    @staticmethod
    def midnight() -> int:
        """Пять минут после ближайшей полуночи в Ереване, в миллисекундах."""
        day = datetime.combine(store.today() + timedelta(days=1), clock(0, 5), store.YEREVAN)
        return int(day.timestamp() * 1000)

    async def alarm(self, _info=None) -> None:
        """Стирает имена, срок которых вышел, даже если на сайт никто не заходит, и удаляет лишние фото."""
        again = self.midnight()
        try:
            with self.app.app_context():
                store.forget_old()
            await self.photos.tidy()
            if not await self.letters.deliver(urgent=True):
                again = min(again, int(time.time() * 1000) + HOUR)
        except Exception:  # сам Cloudflare повторит только шесть раз, а потом забудет про будильник
            self.app.logger.exception("Ежедневная уборка не удалась, повторим через час")
            again = int(time.time() * 1000) + HOUR
        await self.ctx.storage.setAlarm(again)

    # ---------- возврат базы ----------
    async def return_to(self, moment: int | str) -> str:
        """Готовит базу к возврату: moment в миллисекундах или закладка. Возвращает закладку для отмены."""
        storage = self.ctx.storage
        bookmark = moment if isinstance(moment, str) else await storage.getBookmarkForTime(moment)
        return await storage.onNextSessionRestoreBookmark(bookmark)

    async def restart(self) -> None:
        self.ctx.abort("база возвращается к прежнему моменту")


def site(env):
    """Объект со всем сайтом. Место для него выбирает самый первый вызов: ближе всего Восточная Европа."""
    return env.SITE.getByName("aktivup", locationHint="eeur")


class Keeper(WorkerEntrypoint):
    """Вход для scripts/return_database.py. Из интернета его не открыть, только из этого же аккаунта.

    Вызова два: перезапуск обрывает ответ, а в первом ответе закладка для отмены.
    """

    async def return_to(self, moment: int | str) -> str:
        return await site(self.env).return_to(moment)

    async def restart(self) -> None:
        await site(self.env).restart()


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        path = urlsplit(request.url).path
        # Эти адреса Cloudflare не ограничивает по числу запросов, поэтому Flask они не достаются:
        # он один на всех, и перебор имён файлов остановил бы запись на походы
        if path.startswith("/uploads/"):
            return await self.photo(request, path[1:])
        if path.startswith("/static/"):  # то, что есть, Cloudflare уже отдал сам
            return missing()
        return await site(self.env).fetch(request)

    async def photo(self, request, name: str) -> Response:
        if request.method not in ("GET", "HEAD") or not FILE.fullmatch(name):
            return missing()
        try:
            found = await self.env.PHOTOS.get(name, {"onlyIf": request.js_object.headers})
        except JsException:  # странный заголовок If-None-Match
            return missing()
        return photo(found) if found else missing()


def missing() -> Response:
    return Response("Not found", status=404, headers=HEADERS | {"Content-Type": "text/plain"})


def photo(found) -> Response:
    headers = HEADERS | {
        "Content-Type": "image/jpeg",
        "Cache-Control": f"public, max-age={YEAR}, s-maxage=3600",  # как в views/public.py
        "ETag": found.httpEtag,
    }
    body = getattr(found, "body", None)  # нет: у браузера уже есть этот файл
    return Response(body, status=200 if body else 304, headers=headers)
