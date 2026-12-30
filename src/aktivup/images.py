"""Загруженные фото: проверяем, поворачиваем, уменьшаем и сохраняем как JPEG."""

import io
import re
import secrets
from contextlib import suppress

from flask import current_app

try:
    from PIL import Image, ImageOps, UnidentifiedImageError
except ModuleNotFoundError:  # в Cloudflare Pillow не помещается в память, фото там пока не принимаем (AKT-60)
    Image = None

MAX_BYTES = 300_000  # фото тяжелее WhatsApp может не показать рядом со ссылкой
# сторона и качество JPEG: берём первое, что вместилось в MAX_BYTES
SIZES = ((1600, 86), (1600, 76), (1600, 66), (1280, 66), (1024, 60), (800, 60))
UPLOADED = re.compile(r"uploads/[0-9a-f]{24}\.jpg")  # так save() называет файлы, других мы не трогаем

if Image:
    Image.MAX_IMAGE_PIXELS = (
        30_000_000  # больше 60 мегапикселей не берём: такое фото заняло бы гигабайт памяти
    )


class BadImage(Exception):
    pass


def save(upload) -> str:
    """Возвращает путь для базы. В новом файле нет ни EXIF, то есть и координат съёмки, ни комментария."""
    if not Image:
        raise BadImage
    try:
        with Image.open(upload.stream) as source:
            source.draft("RGB", (SIZES[0][0], SIZES[0][0]))  # большой JPEG сразу читается уменьшенным
            picture = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise BadImage from error
    for side, quality in SIZES:
        picture.thumbnail((side, side))
        file = io.BytesIO()
        # без comment Pillow перенёс бы комментарий из исходного файла
        picture.save(file, "JPEG", quality=quality, optimize=True, progressive=True, comment=b"")
        if file.tell() <= MAX_BYTES:
            break
    name = secrets.token_hex(12) + ".jpg"
    (current_app.config["UPLOADS"] / name).write_bytes(file.getbuffer())
    return f"uploads/{name}"


def remove(file: str | None) -> None:
    if file and UPLOADED.fullmatch(file):
        with suppress(OSError):  # Windows не удаляет файл, который сейчас кто-то смотрит
            (current_app.config["UPLOADS"] / file.removeprefix("uploads/")).unlink()
