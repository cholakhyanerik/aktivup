"""Команда flask backup: база и фото в одном zip."""

import io
import os
import sqlite3
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from zipfile import ZipFile

import pytest
from PIL import Image

from aktivup import create_app, db, store

ANI = {"trip": "elbrus", "name": "Անի Թեստ", "phone": "094112233", "seats": "2"}


@pytest.fixture
def backup(app, tmp_path):
    """Запускает команду и возвращает её ответ и готовые копии."""
    folder = tmp_path / "copies"

    def run():
        result = app.test_cli_runner().invoke(args=["backup", str(folder)])
        return result, sorted(folder.iterdir())

    return run


def names(copy, tmp_path):
    """Имена из заявок, которые лежат в копии."""
    with ZipFile(copy) as archive:
        archive.extract("aktivup.db", tmp_path / "opened")
    with closing(sqlite3.connect(tmp_path / "opened" / "aktivup.db")) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        return [name for (name,) in conn.execute("SELECT name FROM bookings ORDER BY id")]


def test_copy_has_requests_and_photos_and_no_key(app, club, visitor, backup, tmp_path):
    visitor.post("/book", ANI)
    picture = io.BytesIO()
    Image.new("RGB", (40, 30), "#cbf222").save(picture, "PNG")
    picture.seek(0)
    club.post("/admin/photos", {"photos": (picture, "a.png")}, content_type="multipart/form-data")
    [photo] = app.config["UPLOADS"].iterdir()

    result, [copy] = backup()
    assert result.exit_code == 0 and copy.name in result.output
    with ZipFile(copy) as archive:
        assert archive.testzip() is None
        assert sorted(archive.namelist()) == ["aktivup.db", f"uploads/{photo.name}"]
        assert archive.read(f"uploads/{photo.name}") == photo.read_bytes()
    assert names(copy, tmp_path) == [ANI["name"]]
    assert ANI["name"] not in result.output and ANI["phone"] not in result.output
    assert f"{app.config['DATABASE']}, заявок: 1" in result.output, "видно, какую базу скопировали"


def test_copy_can_be_made_from_a_read_only_database(app, visitor, backup, tmp_path, monkeypatch):
    """Диск сломался и стал только для чтения: копия нужна именно сейчас. Имён с истёкшим сроком в ней нет."""
    visitor.post("/book", ANI)
    later = store.today() + timedelta(days=200)
    monkeypatch.setattr(store, "today", lambda: later)
    app.config["DATABASE"].chmod(0o444)
    try:
        result, [copy] = backup()
    finally:
        app.config["DATABASE"].chmod(0o600)
    assert result.exit_code == 0 and names(copy, tmp_path) == [""]
    with ZipFile(copy) as archive:
        assert ANI["phone"].encode() not in archive.read("aktivup.db")


def test_copy_is_whole_while_the_site_is_writing(app, visitor, backup, tmp_path):
    visitor.post("/book", ANI)
    with closing(db.connect(app.config["DATABASE"])) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE bookings SET name = 'half done'")
        result, [copy] = backup()
        conn.execute("ROLLBACK")
    assert result.exit_code == 0 and names(copy, tmp_path) == [ANI["name"]]


def test_without_a_folder_the_copy_is_next_to_the_data(app):
    result = app.test_cli_runner().invoke(args=["backup"])
    [copy] = (app.config["DATA_DIR"] / "backups").iterdir()
    assert result.exit_code == 0 and copy.suffix == ".zip"


def test_empty_path_does_not_mean_the_current_folder(app, tmp_path, monkeypatch):
    """Пустая переменная в скрипте не должна положить телефоны в папку проекта."""
    (tmp_path / "project").mkdir()
    monkeypatch.chdir(tmp_path / "project")
    assert app.test_cli_runner().invoke(args=["backup", ""]).exit_code == 2
    assert list(Path().iterdir()) == []


@pytest.mark.parametrize("inside", ["", "deeper"])
def test_copy_never_goes_where_the_site_shows_files(app, inside):
    """/uploads/ и /static/ открываются без пароля."""
    for public in (app.config["UPLOADS"], Path(app.static_folder)):
        before = sorted(public.iterdir())
        result = app.test_cli_runner().invoke(args=["backup", str(public / inside)])
        assert result.exit_code == 1 and sorted(public.iterdir()) == before


@pytest.mark.skipif(os.name == "nt", reason="в Windows права наследуются от папки")
def test_only_the_owner_reads_the_data_and_the_copy(backup, tmp_path):
    _, [copy] = backup()
    create_app({"TESTING": True, "DATA_DIR": tmp_path / "new"})
    assert [oct(path.stat().st_mode & 0o777) for path in (copy, copy.parent, tmp_path / "new")] == [
        "0o600",
        "0o700",
        "0o700",
    ]


def test_failed_copy_leaves_nothing_behind(club, backup, monkeypatch):
    def full(*_args, **_kwargs):
        raise OSError("No space left on device")

    monkeypatch.setattr(ZipFile, "writestr", full)
    result, copies = backup()
    assert result.exit_code == 1 and "No space left" in result.output
    assert copies == []


def test_next_copy_removes_an_unfinished_one(backup, tmp_path):
    """Процесс убили посреди копии: в .part уже лежат телефоны."""
    (tmp_path / "copies").mkdir()
    (tmp_path / "copies" / "aktivup-2027-01-01-000000.part").write_text("094112233")
    _, copies = backup()
    assert [copy.suffix for copy in copies] == [".zip"]


def test_expired_names_do_not_get_into_the_copy(club, visitor, backup, tmp_path, monkeypatch):
    """Сегодня на сайт ещё никто не заходил, поэтому имена ещё не стёрты."""
    club.post("/admin/settings/keep", {"keep_days": "30"})
    visitor.post("/book", ANI)
    later = store.today() + timedelta(days=200)
    monkeypatch.setattr(store, "today", lambda: later)
    _, [copy] = backup()
    assert names(copy, tmp_path) == [""]
