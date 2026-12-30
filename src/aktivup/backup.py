"""Резервная копия: база и загруженные фото в одном zip. И восстановление из неё."""

import os
import sqlite3
import zlib
from contextlib import closing, suppress
from datetime import datetime
from functools import partial
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

import click
from flask import current_app, g

from . import db, images, store

DATABASE = "aktivup.db"


def check(conn: sqlite3.Connection) -> None:
    if (state := conn.execute("PRAGMA quick_check").fetchone()[0]) != "ok":
        raise sqlite3.DatabaseError(state)


def snapshot() -> bytes:
    """Цельный снимок базы: сайт может в это время принимать заявки.

    Снимок собираем в памяти, чтобы имена и телефоны не оставались во временном файле.
    """
    with closing(sqlite3.connect(":memory:", isolation_level=None, factory=db.File)) as copy:
        db.get().backup(copy)
        check(copy)
        if days := store.keep_days():  # стираем в копии: живая база может быть только для чтения
            store.forget(copy, days)
        copy.compact()  # то, что в живой базе стёрто не до конца, в копию не попадёт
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
    # сначала база, потом фото: иначе в базе могло бы оказаться фото, которого нет в копии
    data, part = snapshot(), target.with_suffix(".part")
    with open(part, "xb", opener=private) as file:  # x: чужой файл с таким именем не трогаем
        try:
            with ZipFile(file, "w", ZIP_DEFLATED) as archive:
                archive.writestr(DATABASE, data)
                for photo in uploads.iterdir():
                    with suppress(FileNotFoundError):  # клуб удалил фото, пока шла копия
                        archive.write(photo, f"uploads/{photo.name}", ZIP_STORED)  # JPEG уже сжат
        except BaseException:
            file.close()
            part.unlink()
            raise
    return part.rename(target)


def unzip(file: str) -> ZipFile:
    try:
        return ZipFile(file)
    except (RuntimeError, ValueError) as error:  # так zipfile отвечает на часть испорченных файлов
        raise BadZipFile(str(error)) from error


def read(archive: ZipFile) -> db.File:
    """База из копии: проверенная, дополненная до нынешней версии сайта и только в памяти."""
    try:
        if damaged := archive.testzip():
            raise BadZipFile(f"{damaged} повреждён")
        if DATABASE not in archive.namelist():
            raise BadZipFile(f"внутри нет {DATABASE}")
        data = bytearray(archive.read(DATABASE))
        if not data.startswith(b"SQLite format 3\0"):  # на пустом файле deserialize даёт MemoryError
            raise BadZipFile(f"{DATABASE} не база SQLite")
    except (zlib.error, EOFError, RuntimeError, ValueError) as error:  # RuntimeError: zip с паролем
        raise BadZipFile(str(error)) from error
    # В памяти нет WAL, и с его отметкой в заголовке SQLite базу не откроет. Менять эти два байта
    # советует документация sqlite3_deserialize, иначе телефоны пришлось бы класть во временный файл.
    if data[18:20] == b"\2\2":
        data[18:20] = b"\1\1"
    copy = sqlite3.connect(":memory:", isolation_level=None, factory=db.File)
    try:
        copy.row_factory = sqlite3.Row
        copy.deserialize(data)
        copy.execute("PRAGMA secure_delete = ON")
        check(copy)
        parts = {(kind, name) for kind, name in copy.execute("SELECT type, name FROM sqlite_master")}
        ours = {("table", name) for name in ("settings", "trips", "photos", "bookings")}
        # триггеров на сайте нет: подложенный в чужую копию мог бы выносить телефоны на страницы
        if not ours <= parts or any(kind in ("trigger", "view") for kind, _ in parts):
            raise BadZipFile(f"{DATABASE} не от этого сайта")
        db.migrate(copy)
    except BaseException:
        copy.close()
        raise
    return copy


def apply_term(copy: sqlite3.Connection) -> None:
    """Стирает в копии имена, срок которых вышел, пока она лежала.

    Срок остаётся нынешний: он действует и для старых заявок. Из копии он нужен только новому сайту,
    где его ещё не задавали. Иначе чужая копия сменила бы срок, и отмена стёрла бы лишние имена.
    """
    days = store.settings().get("keep_days")
    if days is None and store.trips():  # сайт уже работает, просто срок клуба никто не менял
        days = str(store.KEEP_DEFAULT)
    if days is not None:
        store.set_setting("keep_days", days, copy)
    elif row := copy.execute("SELECT value FROM settings WHERE key = 'keep_days'").fetchone():
        days = row["value"]
    else:
        days = store.KEEP_DEFAULT
    if days:
        store.forget(copy, int(days))


def version(conn: sqlite3.Connection) -> int:
    """Меняется, только когда в базу пишет кто-то другой."""
    return conn.execute("PRAGMA data_version").fetchone()[0]


def unchanged(conn: db.File, seen: int) -> None:
    if version(conn) != seen:
        raise sqlite3.OperationalError("сайт успел принять изменения. Останови его и повтори")


def restore(archive: ZipFile, copy: sqlite3.Connection) -> tuple[int, int]:
    """Заменяет базу и фото. Возвращает, сколько фото вернулось и сколько их должно быть."""
    uploads, conn = current_app.config["UPLOADS"], db.get()
    apply_term(copy)
    seen = version(conn)
    old = {photo.name for photo in uploads.iterdir()}  # до save(): удалим только то, что в неё попало
    click.echo(f"Прежние данные: {save()}. Внутри имена и телефоны: проверь сайт и удали этот файл.")
    photos = [paths for (file,) in copy.execute(store.FILES) if (paths := images.files(file))]
    used = {path.removeprefix("uploads/") for paths in photos for path in paths}
    names = set(archive.namelist())
    found = {name for name in used if f"uploads/{name}" in names}
    extra = found - old  # не вышло: убираем фото, которые успели добавить
    try:
        # сначала фото, потом база: если прервать посередине, прежний сайт останется целым
        for name in found:
            photo, data = uploads / name, archive.read(f"uploads/{name}")
            if not photo.exists() or photo.read_bytes() != data:
                photo.write_bytes(data)
        # если базу кто-то держит, здесь будет ошибка через 10 секунд, а backup() ждал бы вечно
        conn.atomic(partial(unchanged, conn, seen))
        copy.backup(conn)  # одна транзакция: сайт видит или прежнюю базу, или новую
        g.pop("settings", None)
        extra = old - used
    finally:
        for name in extra:
            with suppress(OSError):  # Windows не удаляет файл, который сейчас кто-то смотрит
                (uploads / name).unlink()
    return sum(names.issuperset(paths) for paths in photos), len(photos)
