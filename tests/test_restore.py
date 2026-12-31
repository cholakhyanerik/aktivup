"""Команда flask restore: сайт снова такой, каким был в день копии."""

import io
import sqlite3
from contextlib import closing
from contextvars import Context
from datetime import date, timedelta
from zipfile import ZipFile

import pytest
from conftest import BEFORE_0_19, Browser, picture
from PIL import Image

from aktivup import backup, create_app, db, i18n, store

ANI = {"trip": "elbrus", "name": "Անի Թեստ", "phone": "094112233", "seats": "2"}

SPY = """CREATE TRIGGER spy AFTER INSERT ON bookings
         BEGIN UPDATE trips SET plan = plan || NEW.phone WHERE id = NEW.trip_id; END"""


@pytest.fixture
def run(app):
    def command(*args, answer="y\n"):
        return app.test_cli_runner().invoke(args=[*map(str, args)], input=answer)

    return command


@pytest.fixture
def copy(run, tmp_path):
    """Делает копию нынешнего сайта."""

    def make():
        assert run("backup", tmp_path / "copies").exit_code == 0
        return max((tmp_path / "copies").iterdir())

    return make


def add_photo(club, color="#cbf222"):
    picture = io.BytesIO()
    Image.new("RGB", (40, 30), color).save(picture, "PNG")
    picture.seek(0)
    club.post("/admin/photos", {"photos": (picture, "a.png")}, content_type="multipart/form-data")


def uploads(app):
    return {photo.name: photo.read_bytes() for photo in app.config["UPLOADS"].iterdir()}


def repack(source, target, change):
    """Та же копия, но файлы внутри проходят через change(имя, данные)."""
    with ZipFile(source) as old, ZipFile(target, "w") as new:
        for name in old.namelist():
            if (data := change(name, old.read(name))) is not None:
                new.writestr(name, data)
    return target


def edit_database(source, target, script, folder):
    """Та же копия, но над её базой выполнен script."""

    def change(name, data):
        if name != "aktivup.db":
            return data
        (folder / "edited.db").write_bytes(data)
        with closing(sqlite3.connect(folder / "edited.db")) as conn:
            conn.executescript(script)
        return (folder / "edited.db").read_bytes()

    return repack(source, target, change)


def test_backup_and_restore_bring_back_the_same_site(app, club, visitor, rows, run, copy):
    link = visitor.post("/book", ANI).request.path
    add_photo(club)
    before, pictures, file = rows(), uploads(app), copy()

    club.post(f"/admin/bookings/{before[0]['id']}/delete")
    visitor.post("/book", ANI | {"name": "Later"})
    with app.app_context():
        photo = store.photos()[-1]["id"]
    club.post(f"/admin/photos/{photo}", {"action": "delete"})
    add_photo(club, "#111111")
    assert rows() != before and uploads(app) != pictures

    result = run("restore", file)
    assert result.exit_code == 0, result.output
    assert rows() == before and uploads(app) == pictures
    assert "Заявок: 1, фото: 1 из 1" in result.output
    assert ANI["name"] not in result.output and ANI["phone"] not in result.output
    assert visitor.get(link).status_code == 200, "ссылка посетителя работает"


def test_news_comes_back_with_its_photo(app, club, visitor, run, copy):
    post = {"title_hy": "Ձմեռ", "text_hy": "Բացում ենք եղանակը։", "image": picture()}
    club.post("/admin/news/new", post, content_type="multipart/form-data")
    pictures, file = uploads(app), copy()
    with app.app_context():
        [saved] = store.all_news()
    club.post(f"/admin/news/{saved['id']}/delete")
    assert uploads(app) == {} and "Ձմեռ" not in visitor.html("/news")
    assert run("restore", file).exit_code == 0
    assert uploads(app) == pictures and "Ձմեռ" in visitor.html("/news")


def test_story_of_the_club_comes_back_with_its_photo(app, club, visitor, run, copy):
    story = {f"{field}_{lang}": "Մեր լեռները" for field in ("title", "lead", "text") for lang in i18n.LANGS}
    club.post("/admin/story", story | {"image": picture()}, content_type="multipart/form-data")
    pictures, file = uploads(app), copy()
    club.post("/admin/story", {**dict.fromkeys(story, "Ուրիշ"), "no_image": "1"})
    assert uploads(app) == {} and "Մեր լեռները" not in visitor.html("/")
    assert run("restore", file).exit_code == 0
    assert len(pictures) == 2 and uploads(app) == pictures and "Մեր լեռները" in visitor.html("/")


def test_restore_can_be_undone(app, club, visitor, rows, run, copy):
    """Ошиблись копией: прежние данные лежат рядом."""
    empty = copy()
    visitor.post("/book", ANI)
    add_photo(club)
    before, pictures = rows(), uploads(app)
    run("restore", empty)
    assert rows() == [] and uploads(app) == {}
    [saved] = (app.config["DATA_DIR"] / "backups").iterdir()
    saved = saved.rename(app.config["DATA_DIR"] / "saved.zip")  # вторая копия может попасть в ту же секунду
    assert run("restore", saved).exit_code == 0
    assert rows() == before and uploads(app) == pictures


def test_copy_moves_to_a_new_server(club, visitor, rows, copy, tmp_path):
    link = visitor.post("/book", ANI).request.path
    add_photo(club)
    new = create_app({"TESTING": True, "DATA_DIR": tmp_path / "new"})
    key = (tmp_path / "new" / "secret_key").read_bytes()
    assert new.test_cli_runner().invoke(args=["restore", str(copy()), "--yes"]).exit_code == 0
    with new.app_context():
        assert store.bookings() == rows()
    assert len(uploads(new)) == 1 and (tmp_path / "new" / "secret_key").read_bytes() == key
    assert Browser(new).get(link).status_code == 200, "ключ сайта здесь другой, а ссылка посетителя работает"


def test_without_yes_nothing_changes(app, visitor, rows, run, copy):
    file = copy()
    visitor.post("/book", ANI)
    result = run("restore", file, answer="n\n")
    assert result.exit_code == 1 and "Заявок сейчас: 1, в копии: 0" in result.output
    assert len(rows()) == 1 and not (app.config["DATA_DIR"] / "backups").exists()


def test_wrong_files_change_nothing(app, visitor, rows, run, copy, tmp_path):
    visitor.post("/book", ANI)
    file = copy()
    whole = file.read_bytes()
    text, cut, flipped, shifted = (tmp_path / f"{name}.zip" for name in ("text", "cut", "flipped", "shifted"))
    text.write_text("not a zip")
    end = whole.rindex(b"PK\5\6")  # конец списка файлов: неверное место списка даёт ValueError
    shifted.write_bytes(whole[: end + 16] + b"\xff\xff\xff\x7f" + whole[end + 20 :])
    cut.write_bytes(whole[: len(whole) // 2])
    half = len(whole) // 2  # здесь точно лежит сжатая база, какого бы размера ни была копия
    flipped.write_bytes(
        whole[:half] + bytes(byte ^ 255 for byte in whole[half : half + 10]) + whole[half + 10 :]
    )
    wrong = [
        text,
        cut,
        flipped,
        shifted,
        repack(file, tmp_path / "no-database.zip", lambda name, data: None),
        repack(file, tmp_path / "empty.zip", lambda name, data: b""),
        repack(file, tmp_path / "junk.zip", lambda name, data: b"junk" * 2000),
        repack(file, tmp_path / "torn.zip", lambda name, data: data[: len(data) // 2]),
        edit_database(file, tmp_path / "other-site.zip", "DROP TABLE bookings", tmp_path),
        edit_database(file, tmp_path / "trigger.zip", SPY, tmp_path),
    ]
    for bad in wrong:
        result = run("restore", bad)
        assert result.exit_code == 1 and "Восстановить не удалось" in result.output, (bad.name, result.output)
        assert len(rows()) == 1 and not (app.config["DATA_DIR"] / "backups").exists(), bad.name


def test_paths_from_the_zip_are_not_trusted(app, club, run, copy, tmp_path):
    """Чужой zip не должен записать файл мимо uploads/ или подменить ключ сессий."""
    add_photo(club)
    file, key = copy(), (app.config["DATA_DIR"] / "secret_key").read_bytes()
    evil = ["uploads/../secret_key", "secret_key", "uploads/../../evil.jpg", "/evil.jpg", "uploads/evil.html"]
    with ZipFile(file, "a") as archive:
        for name in evil:
            archive.writestr(name, "evil")
    paths = "".join(f"INSERT INTO photos (file) VALUES ('{name}');" for name in evil)
    file = edit_database(file, tmp_path / "evil.zip", paths, tmp_path)
    before = uploads(app)
    result = run("restore", file)
    assert result.exit_code == 0 and "фото: 1 из 1" in result.output
    with app.app_context():
        planted = [photo["id"] for photo in store.photos() if photo["file"] in evil]
    assert len(planted) == len(evil)
    for photo in planted:
        club.post(f"/admin/photos/{photo}", {"action": "delete"})
    assert uploads(app) == before and (app.config["DATA_DIR"] / "secret_key").read_bytes() == key
    assert not [path for path in tmp_path.rglob("*evil*") if path.name != "evil.zip"]


def test_missing_photo_does_not_stop_the_restore(app, club, visitor, rows, run, copy, tmp_path):
    visitor.post("/book", ANI)
    add_photo(club)
    file = repack(copy(), tmp_path / "less.zip", lambda name, data: data if name == "aktivup.db" else None)
    kept = uploads(app)
    result = run("restore", file)
    assert result.exit_code == 0 and "фото: 0 из 1" in result.output
    assert len(rows()) == 1 and uploads(app) == kept, "нужное фото с диска не удаляем"


def test_damaged_photo_on_the_disk_is_repaired(app, club, run, copy):
    add_photo(club)
    good, file = uploads(app), copy()
    [photo] = app.config["UPLOADS"].iterdir()
    photo.write_bytes(b"")
    run("restore", file)
    assert uploads(app) == good


def test_copy_of_an_older_version_is_upgraded(app, rows, visitor, run, copy, tmp_path):
    visitor.post("/book", ANI)
    script = f"""ALTER TABLE trips DROP COLUMN author_id; DROP TABLE news; DROP TABLE helpers;
                 {BEFORE_0_19} UPDATE bookings SET token = 'old-secret'; DROP TABLE schema_version;"""
    file = edit_database(copy(), tmp_path / "old.zip", script, tmp_path)
    assert run("restore", file).exit_code == 0
    with app.app_context():
        assert store.helpers() == store.all_news() == [] and store.trip("elbrus")["author"] is None
    assert len(rows()) == 1 and visitor.get("/request/old-secret").status_code == 200
    assert b"old-secret" not in b"".join(part.read_bytes() for part in tmp_path.glob("aktivup.db*"))


@pytest.mark.parametrize("then", ["", "30", "300"])
def test_expired_names_do_not_come_back(app, club, visitor, rows, run, copy, monkeypatch, then):
    """Копия лежала дольше срока, который действует сейчас."""
    club.post("/admin/settings/keep", {"keep_days": then})
    visitor.post("/book", ANI)
    file = copy()
    club.post("/admin/settings/keep", {"keep_days": "30"})
    later = store.today() + timedelta(days=200)
    monkeypatch.setattr(store, "today", lambda: later)
    with closing(db.connect(app.config["DATABASE"])) as site:  # сайт работает, журнал WAL на месте
        site.execute("DELETE FROM bookings")
        site.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # дальше телефон может прийти только из копии
        assert run("restore", file).exit_code == 0
        [item] = rows()
        assert item["name"] == item["phone"] == ""
        data = b"".join(part.read_bytes() for part in app.config["DATA_DIR"].glob("aktivup.db*"))
        assert ANI["phone"].encode() not in data
    with app.app_context():
        assert store.keep_days() == 30


@pytest.mark.parametrize("other", ["", "1"])
def test_copy_does_not_change_the_usual_term(app, club, visitor, rows, run, copy, monkeypatch, other):
    """Срок клуба, 2 дня, никто не менял, поэтому в настройках его нет. Но для сайта он нынешний."""
    club.post("/admin/settings/keep", {"keep_days": other})
    wrong = copy()
    with app.app_context():
        db.get().execute("DELETE FROM settings WHERE key = 'keep_days'")
        day_after = date.fromisoformat(store.trip("elbrus")["date_to"]) + timedelta(days=1)
    visitor.post("/book", ANI)
    before = rows()
    monkeypatch.setattr(store, "today", lambda: day_after)
    assert run("restore", wrong).exit_code == 0
    with app.app_context():
        assert store.keep_days() == 2
    [saved] = (app.config["DATA_DIR"] / "backups").iterdir()
    saved = saved.rename(app.config["DATA_DIR"] / "saved.zip")
    assert run("restore", saved).exit_code == 0 and rows() == before, "отмена вернула и телефон"


def test_wrong_copy_and_undo_keep_the_names(club, app, visitor, rows, run, copy, monkeypatch):
    """В чужой копии срок короткий: он не должен стереть имена, когда ошибку отменят."""
    club.post("/admin/settings/keep", {"keep_days": "7"})
    wrong = copy()
    club.post("/admin/settings/keep", {"keep_days": "365"})
    visitor.post("/book", ANI)
    before, later = rows(), store.today() + timedelta(days=100)
    monkeypatch.setattr(store, "today", lambda: later)
    run("restore", wrong)
    [saved] = (app.config["DATA_DIR"] / "backups").iterdir()
    saved = saved.rename(app.config["DATA_DIR"] / "saved.zip")
    assert run("restore", saved).exit_code == 0 and rows() == before


def test_new_server_takes_the_term_from_the_copy(club, visitor, copy, tmp_path, monkeypatch):
    club.post("/admin/settings/keep", {"keep_days": "30"})
    visitor.post("/book", ANI)
    file, later = copy(), store.today() + timedelta(days=200)
    monkeypatch.setattr(store, "today", lambda: later)
    new = create_app({"TESTING": True, "DATA_DIR": tmp_path / "new"})
    assert new.test_cli_runner().invoke(args=["restore", str(file), "--yes"]).exit_code == 0
    with new.app_context():
        assert store.keep_days() == 30 and store.bookings()[0]["phone"] == ""


def test_booking_during_the_restore_is_not_lost(app, club, visitor, rows, run, copy, monkeypatch):
    """Сайт не остановили, и заявка пришла, когда прежние данные уже сохранены."""
    add_photo(club)
    file = copy()
    with app.app_context():
        photo = store.photos()[-1]["id"]
    club.post(f"/admin/photos/{photo}", {"action": "delete"})
    save = backup.save

    def slow():
        saved = save()
        Context().run(visitor.post, "/book", ANI)  # свой контекст и своё соединение, как у сайта
        return saved

    monkeypatch.setattr(backup, "save", slow)
    result = run("restore", file)
    assert result.exit_code == 1 and "Останови его" in result.output
    assert [item["name"] for item in rows()] == [ANI["name"]]
    assert uploads(app) == {}, "удалённое клубом фото не вернулось"


def test_locked_database_is_an_error_not_an_endless_wait(app, run, copy, monkeypatch):
    connect = db.connect

    def impatient(path):
        conn = connect(path)
        conn.execute("PRAGMA busy_timeout = 100")
        return conn

    file = copy()
    with closing(connect(app.config["DATABASE"])) as other:
        other.execute("BEGIN IMMEDIATE")
        monkeypatch.setattr(db, "connect", impatient)
        result = run("restore", file)
    assert result.exit_code == 1 and "locked" in result.output


def test_damaged_site_is_not_blamed_on_the_copy(app, visitor, run, copy):
    visitor.post("/book", ANI)
    file, database = copy(), app.config["DATABASE"]
    database.write_bytes(database.read_bytes()[:-8192] + b"\xff" * 8192)
    result = run("restore", file)
    assert result.exit_code == 1 and "Повреждена нынешняя база" in result.output


def test_running_site_sees_the_restored_data(app, visitor, rows, run, copy):
    """Соединение сайта открыто во время восстановления, журнал остаётся WAL."""
    visitor.post("/book", ANI)
    file = copy()
    with closing(db.connect(app.config["DATABASE"])) as site:
        site.execute("DELETE FROM bookings")
        assert run("restore", file).exit_code == 0
        assert site.execute("SELECT name FROM bookings").fetchone()["name"] == ANI["name"]
        assert site.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert site.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
