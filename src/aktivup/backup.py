"""Резервная копия: база и загруженные фото в одном zip."""

import os
import sqlite3
from contextlib import closing, suppress
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from flask import current_app

from . import db, store


def snapshot() -> bytes:
    """Цельный снимок базы: сайт может в это время принимать заявки.

    Снимок собираем в памяти, чтобы имена и телефоны не оставались во временном файле.
    """
    with closing(sqlite3.connect(":memory:")) as copy:
        db.get().backup(copy)
        if (state := copy.execute("PRAGMA quick_check").fetchone()[0]) != "ok":
            raise sqlite3.DatabaseError(state)
        return copy.serialize()


def private(path: str, flags: int) -> int:
    """Внутри имена и телефоны: файл читает только владелец. В Windows это решают права папки."""
    return os.open(path, flags, 0o600)


def save(folder: Path | None = None) -> Path:
    """Делает копию и возвращает её путь. Ключа сессий в ней нет: с ним чужой вошёл бы в /admin."""
    uploads = current_app.config["UPLOADS"]
    folder = (folder or current_app.config["DATA_DIR"] / "backups").resolve()
    if any(folder.is_relative_to(Path(public).resolve()) for public in (uploads, current_app.static_folder)):
        raise PermissionError(f"файлы из {folder} открываются на сайте без пароля")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / f"aktivup-{datetime.now(store.YEREVAN):%Y-%m-%d-%H%M%S}.zip"
    if target.exists():
        raise FileExistsError(f"{target} уже есть")
    for unfinished in folder.glob("aktivup-*.part"):  # прошлый запуск убили, а внутри телефоны
        unfinished.unlink()
    store.forget_old()
    # сначала база, потом фото: иначе в базе могло бы оказаться фото, которого нет в копии
    data, part = snapshot(), target.with_suffix(".part")
    with open(part, "xb", opener=private) as file:  # x: чужой файл с таким именем не трогаем
        try:
            with ZipFile(file, "w", ZIP_DEFLATED) as archive:
                archive.writestr("aktivup.db", data)
                for photo in uploads.iterdir():
                    with suppress(FileNotFoundError):  # клуб удалил фото, пока шла копия
                        archive.write(photo, f"uploads/{photo.name}", ZIP_STORED)  # JPEG уже сжат
        except BaseException:
            file.close()
            part.unlink()
            raise
    return part.rename(target)
