"""Загруженные фото: проверяем, поворачиваем, уменьшаем и сохраняем как JPEG."""

import re
import secrets
from contextlib import suppress

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SIDE = 1600
UPLOADED = re.compile(r"uploads/[0-9a-f]{24}\.jpg")  # так save() называет файлы, других мы не трогаем


class BadImage(Exception):
    pass


def save(upload) -> str:
    """Возвращает путь для базы. В новом файле нет ни EXIF, то есть и координат съёмки, ни комментария."""
    try:
        with Image.open(upload.stream) as source:
            picture = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise BadImage from error
    picture.thumbnail((MAX_SIDE, MAX_SIDE))
    name = secrets.token_hex(12) + ".jpg"
    target = current_app.config["UPLOADS"] / name
    # без comment Pillow перенёс бы комментарий из исходного файла
    picture.save(target, "JPEG", quality=86, optimize=True, progressive=True, comment=b"")
    return f"uploads/{name}"


def remove(file: str | None) -> None:
    if file and UPLOADED.fullmatch(file):
        with suppress(OSError):  # Windows не удаляет файл, который сейчас кто-то смотрит
            (current_app.config["UPLOADS"] / file.removeprefix("uploads/")).unlink()
