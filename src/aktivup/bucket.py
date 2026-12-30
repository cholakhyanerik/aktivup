"""Фото в Cloudflare: уменьшает их Images, хранит R2. На компьютере то же самое делает images.py.

Flask отвечает не прерываясь, а Images и R2 заставляют ждать. Поэтому новые фото кладём в R2 до Flask, он
получает уже имена файлов, а лишние удаляем после него. Что ещё не решено, помнит база (loose_files): если
сайт остановится посередине, файл удалит tidy(). Самой среды Cloudflare здесь нет, модуль проверяют
обычные тесты.
"""

import logging
from collections.abc import Awaitable, Callable

from flask import Flask

from . import images, store

log = logging.getLogger(__name__)

type Shrink = Callable[[object, int, int], Awaitable[bytes]]  # фото, сторона, качество → JPEG


class Photos:
    def __init__(self, app: Flask, bucket, shrink: Shrink, failure: type[Exception]):
        """failure: чем Images и R2 сообщают об ошибке."""
        self._app, self._bucket, self._shrink, self._failure = app, bucket, shrink, failure
        self._ready: set[str] = set()  # уже в R2, Flask их ещё не видел
        self._loose: set[str] = set()  # после ответа Flask проверить, нужны ли они

    # ---------- до Flask ----------
    async def accept(self, photo) -> str:
        """Уменьшает фото, кладёт его в R2 и возвращает путь для базы. Пусто: это не фото."""
        try:
            data = first = await self._shrink(photo, *images.SIZES[0])
            for size in images.SIZES[1:]:
                if len(data) <= images.MAX_BYTES:
                    break
                data = await self._shrink(first, *size)  # не из оригинала: его 20 МБ шли бы туда каждый раз
            data, width, height = clean(data)
            name = images.new_name(width, height)
            ready = {name: data}
            for path in images.files(name):
                if path != name:
                    ready[path] = clean(await self._shrink(data, *images.SMALL))[0]
        except (self._failure, OSError, ValueError) as error:
            log.warning("Фото не принято: %s", error)
            return ""
        with self._app.app_context():
            store.loosen(name)  # раньше самого файла: иначе о нём никто бы не узнал
        try:
            for path, content in ready.items():
                await self._bucket.put(path, content, {"httpMetadata": {"contentType": "image/jpeg"}})
        except self._failure as error:  # остальная форма цела, а файл, который успел лечь, удалит tidy()
            log.error("Фото не сохранено: %s", error)
            return ""
        self._ready.add(name)
        return name

    # ---------- внутри Flask, вместо images.save и images.remove ----------
    def take(self, upload) -> str:
        """Вместо фото в форме лежит имя, которое дал accept(). Любому другому содержимому не верим."""
        name = upload.stream.read(100).decode("ascii", "replace")
        if name not in self._ready:
            raise images.BadImage
        return name

    def drop(self, file: str) -> None:
        store.loosen(file)
        self._loose.add(file)

    # ---------- после Flask ----------
    async def settle(self, accepted: list[str]) -> None:
        """Удаляет то, что клуб убрал, и новые фото, которые не пригодились: в форме была ошибка."""
        self._ready.difference_update(accepted)
        found, self._loose = self._loose.union(accepted), set()
        if found:
            await self._decide(found)

    async def tidy(self) -> None:
        """Раз в день: то, что не удалилось сразу. Свежие не трогаем, их форму сайт ещё разбирает."""
        with self._app.app_context():
            found = store.loose_files()
        if found:
            await self._decide(found)

    async def _decide(self, found: set[str]) -> None:
        with self._app.app_context():
            extra = [path for file in found if store.unused(file) for path in images.files(file)]
        try:
            if extra:
                await self._bucket.delete(extra)
        except self._failure as error:  # посетитель тут ни при чём, tidy() попробует ещё раз
            log.error("Фото не удалены, попробуем завтра: %s", error)
            return
        with self._app.app_context():
            store.settle(found)


COLOURS = ((b"\xe2", b"ICC_P"), (b"\xee", b"Adobe"))  # без этих двух блоков браузер ошибётся с цветами


def clean(data: bytes) -> tuple[bytes, int, int]:
    """JPEG без EXIF и комментариев, его ширина и высота.

    Cloudflare сам убирает координаты съёмки, но оставляет подпись автора, и отключить это нельзя.
    """
    parts, place, size = [data[:2]], 2, None
    while (kind := data[place + 1 : place + 2]) != b"\xda":  # с DA начинается сама картинка
        end = place + 2 + int.from_bytes(data[place + 2 : place + 4])
        if data[:2] != b"\xff\xd8" or data[place : place + 1] != b"\xff" or end >= len(data):
            raise ValueError("Images вернул не JPEG")
        if kind in (b"\xc0", b"\xc1", b"\xc2"):
            size = int.from_bytes(data[place + 7 : place + 9]), int.from_bytes(data[place + 5 : place + 7])
        extra = b"\xe1" <= kind <= b"\xef" or kind == b"\xfe"
        if not extra or (kind, data[place + 4 : place + 9]) in COLOURS:
            parts.append(data[place:end])
        place = end
    if not size:
        raise ValueError("В JPEG нет размера")
    return b"".join([*parts, data[place:]]), *size
