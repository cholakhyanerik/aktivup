"""Загруженные фото: проверяем, поворачиваем, уменьшаем и сохраняем как JPEG.

На компьютере это делает Pillow, файлы лежат в папке uploads. В Cloudflare то же самое делает bucket.Photos.
"""

import io
import re
import secrets
from contextlib import suppress

from flask import current_app

try:
    from PIL import Image, ImageOps, UnidentifiedImageError
except ModuleNotFoundError:  # в Cloudflare Pillow не помещается в память, там его заменяет bucket.Photos
    Image = None

MAX_BYTES = 300_000  # фото тяжелее WhatsApp может не показать рядом со ссылкой
# сторона и качество JPEG: берём первое, что вместилось в MAX_BYTES
SIZES = ((1600, 86), (1600, 76), (1600, 66), (1280, 66), (1024, 60), (800, 60))
SMALL = (960, 72)  # копия для телефона
MAX_PHOTOS = 30  # в одной форме: бесплатно Images делает 5000 фото в месяц, и украденный код съел бы их все
MAX_PHOTO_MB = 20  # одно фото, больше не берёт Images
# Так new_name() называет файлы, других мы не трогаем. У фото до 0.18.0 размера в имени нет, и копии тоже
UPLOADED = re.compile(r"uploads/[0-9a-f]{24}(?:-([1-9]\d{0,3})x([1-9]\d{0,3}))?\.jpg")
FILE = re.compile(
    r"uploads/[0-9a-f]{24}(-\d{1,4}x\d{1,4}(-s)?)?\.jpg"
)  # само фото или его копия для телефона

if Image:
    Image.MAX_IMAGE_PIXELS = (
        30_000_000  # больше 60 мегапикселей не берём: такое фото заняло бы гигабайт памяти
    )


class BadImage(Exception):
    pass


# ---------- имена файлов ----------
def new_name(width: int, height: int) -> str:
    """Путь для базы. По размеру в имени страница знает, есть ли копия для телефона и какой она ширины."""
    return f"uploads/{secrets.token_hex(12)}-{width}x{height}.jpg"


def size(file: str) -> tuple[int, int] | None:
    found = UPLOADED.fullmatch(file)
    return (int(found[1]), int(found[2])) if found and found[1] else None


def copies(file: str) -> dict[str, int]:
    """Все файлы одного фото и их ширина, сначала копия для телефона. Пусто: ширина неизвестна."""
    if not (known := size(file)):
        return {}
    width, side = known[0], max(known)
    if side <= SMALL[0]:
        return {file: width}
    return {file.replace(".jpg", "-s.jpg"): max(1, round(width * SMALL[0] / side)), file: width}


def files(file: str) -> list[str]:
    """Что удалить или сохранить вместе с этим фото. Пусто: это не загруженное фото."""
    return [*copies(file)] or ([file] if UPLOADED.fullmatch(file) else [])


# ---------- сохранить и удалить ----------
def save(upload) -> str:
    """Возвращает путь для базы. В новом файле нет ни EXIF, то есть и координат съёмки, ни комментария."""
    if photos := current_app.config.get("PHOTOS"):
        return photos.take(upload)
    try:
        with Image.open(upload.stream) as source:
            source.draft("RGB", (SIZES[0][0], SIZES[0][0]))  # большой JPEG сразу читается уменьшенным
            picture = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise BadImage from error
    for side, quality in SIZES:
        data = jpeg(picture, side, quality)
        if len(data) <= MAX_BYTES:
            break
    name = new_name(*picture.size)
    for path in files(name):
        content = data if path == name else jpeg(picture, *SMALL)
        (current_app.config["UPLOADS"] / path.removeprefix("uploads/")).write_bytes(content)
    return name


def jpeg(picture, side: int, quality: int) -> bytes:
    """Уменьшает само фото и сжимает его."""
    picture.thumbnail((side, side))
    file = io.BytesIO()
    # без comment Pillow перенёс бы комментарий из исходного файла
    picture.save(file, "JPEG", quality=quality, optimize=True, progressive=True, comment=b"")
    return file.getvalue()


def remove(file: str | None) -> None:
    if not file or not UPLOADED.fullmatch(file):
        return
    if photos := current_app.config.get("PHOTOS"):
        photos.drop(file)
        return
    for path in files(file):
        with suppress(OSError):  # Windows не удаляет файл, который сейчас кто-то смотрит
            (current_app.config["UPLOADS"] / path.removeprefix("uploads/")).unlink()
