"""Релиз начинается с пустого сайта: клуб сам добавляет походы, фото и новости в /admin."""

import re
from contextlib import closing
from datetime import timedelta

import pytest
from conftest import BEFORE_0_19, picture

import aktivup
from aktivup import create_app, db, i18n, store


@pytest.fixture
def app(empty_app):
    return empty_app  # visitor и club из conftest.py открывают пустой сайт


def pictures(page):
    return re.findall(r'<img [^>]*src="([^"]+)"', page)


def add_photo(club):
    club.post("/admin/photos", {"photos": picture((60, 40))}, content_type="multipart/form-data")


def test_new_site_has_only_contacts(app):
    with app.app_context():
        assert store.trips() == store.photos() == store.all_news() == store.helpers() == []
        assert store.settings().keys() == {"whatsapp", "instagram", "payment", "password"}


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
def test_pages_say_that_there_is_nothing_yet(visitor, lang):
    visitor.get(f"/lang/{lang}")
    t = i18n.texts(lang)
    expected = {
        "/": t["cP2"],
        "/hikes": t["no_trips"],
        "/hikes?c=ge": t["no_trips"],
        "/book": t["no_trips"],
        "/news": t["nw"]["none"],
        "/gallery": t["no_photos"],
    }
    for url, text in expected.items():
        page = visitor.html(url)
        assert text in page and pictures(page) == [], url
        assert "/calendar.ics" not in page and "<select" not in page, url


def test_club_starts_from_an_empty_admin_area(club):
    a = i18n.texts("hy")["adm"]
    page = club.html("/admin/")
    assert a["no_trips"] in page
    assert 'href="/admin/trips/new"' in page and 'name="phone"' not in page, "записывать ещё некуда"
    assert a["no_trips"] in club.html("/admin/trips")
    assert i18n.texts("hy")["no_photos"] in club.html("/admin/photos")
    assert i18n.texts("hy")["nw"]["none"] in club.html("/admin/news")


def test_what_the_club_adds_appears_at_once(club, visitor):
    day = (store.today() + timedelta(days=9)).isoformat()
    club.post("/admin/trips/new", {"name_hy": "Արագած", "kind": "climb", "country": "am", "date_from": day})
    club.post("/admin/news/new", {"title_hy": "Սեզոն", "text_hy": "Սկսում ենք։"})
    add_photo(club)
    assert "Արագած" in visitor.html("/") and "Արագած" in visitor.html("/book")
    assert "/calendar.ics" in visitor.html("/hikes") and "Սեզոն" in visitor.html("/news")
    assert len(pictures(visitor.html("/gallery"))) == 1
    assert 'name="phone"' in club.html("/admin/")


def test_home_page_takes_its_pictures_from_the_gallery(club, visitor):
    for _ in range(3):
        add_photo(club)
    club.post("/admin/photos/2", {"action": "save", "caption_hy": "Լճի ափին"})
    gallery = pictures(visitor.html("/gallery"))
    assert pictures(visitor.html("/")) == gallery[:2] and "Լճի ափին" in visitor.html("/")
    club.post("/admin/photos/3", {"action": "first"})
    assert pictures(visitor.html("/")) == [gallery[2], gallery[0]]


def test_restart_brings_nothing_back(app, club):
    """Контакты нового сайта не затирают то, что клуб уже сохранил."""
    club.post("/admin/settings", {"whatsapp": "055 123456", "instagram": "new_club", "payment": "Idram 1"})
    before = settings(app)
    again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})
    assert settings(again) == before and before["instagram"] == "new_club"


def test_data_is_outside_the_project_but_an_old_database_still_opens(tmp_path, monkeypatch):
    """Из папки проекта закрытая копия унесла бы имена и телефоны на Google Диск."""
    home, project = tmp_path / "home", tmp_path / "project"
    monkeypatch.delenv("AKTIVUP_DATA", raising=False)
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))
    monkeypatch.setattr(aktivup, "__file__", str(project / "src/aktivup/__init__.py"))
    (project / "instance").mkdir(parents=True)
    (project / "pyproject.toml").touch()
    assert aktivup.data_dir() == home / ".aktivup"
    (project / "instance/aktivup.db").touch()  # база версии до 1.4.1
    assert aktivup.data_dir() == project / "instance"
    (home / ".aktivup").mkdir(parents=True)
    (home / ".aktivup/aktivup.db").touch()
    assert aktivup.data_dir() == home / ".aktivup"
    monkeypatch.setenv("AKTIVUP_DATA", "~/other")
    assert aktivup.data_dir() == home / "other"


def test_new_password_opens_admin_and_names_its_database(app, visitor):
    """Команда могла взять другую базу, тогда у сайта остался бы прежний пароль."""
    done = app.test_cli_runner().invoke(args=["set-password", "--password", "novyi-parol"])
    assert str(app.config["DATABASE"]) in done.output
    visitor.login("novyi-parol")
    assert visitor.get("/admin/").status_code == 200


def test_site_starts_when_the_database_is_read_only(app):
    """После сбоя Linux оставляет диск только для чтения: страницы и копия данных всё равно нужны."""
    file = app.config["DATABASE"]
    file.chmod(0o444)
    try:
        again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})
        assert again.test_client().get("/").status_code == 200
    finally:
        file.chmod(0o600)


SIS = {
    "id": "sis",
    "name_hy": "Սիս (Փոքր Արարատ)",
    "name_ru": "Сис (Малый Арарат)",
    "name_en": "Sis (Little Ararat)",
    "short_hy": "Սիս",
    "short_ru": "Сис",
    "short_en": "Sis",
    "country": "tr",
    "kind": "climb",
    "date_from": "2027-09-19",
    "date_to": "2027-09-21",
    "height": 3896,
    "capacity": 12,
    "image": "img/trip-sis.svg",
    "peak_x": 90.8,
    "peak_y": 37.9,
}


def old_database(app, booked=False, version=1, **changed):
    """База, созданная до 0.13.0: в ней пример похода и два фото, которых на сайте больше нет."""
    with closing(db.connect(app.config["DATABASE"])) as conn:
        columns = (
            "peak_x REAL",
            "peak_y REAL",
            *(f"short_{lang} TEXT NOT NULL DEFAULT ''" for lang in i18n.LANGS),
        )
        for column in columns:
            conn.execute(f"ALTER TABLE trips ADD COLUMN {column}")
        conn.execute("ALTER TABLE trips DROP COLUMN peak")
        db.insert(conn, "trips", SIS | changed)
        for photo in ("img/lake.jpg", "img/sunset.jpg", "uploads/own.jpg"):
            db.insert(conn, "photos", {"file": photo})
        conn.executescript(BEFORE_0_19)
        if booked:
            conn.execute("""INSERT INTO bookings (code, token, trip_id, name, phone, seats, status)
                            VALUES ('AU-1', 't', 'sis', 'Ani', '094112233', 1, 'new')""")
        conn.execute("DROP TABLE schema_version")  # до 0.17.0 номер схемы лежал в заголовке файла
        conn.execute(f"PRAGMA user_version = {version}")
    create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})


def test_samples_of_old_versions_disappear(app):
    old_database(app)
    with app.app_context():
        assert store.trips() == [] and [photo["file"] for photo in store.photos()] == ["uploads/own.jpg"]


def test_sample_kept_in_the_previous_version_stays(app):
    """0.14.0 примеры уже убрала. Остался поход с заявкой, заявку потом удалили, а поход клубу нужен."""
    old_database(app, version=2, image="img/trip-kackar.svg")
    with app.app_context():
        assert [trip["id"] for trip in store.trips()] == ["sis"]


def test_database_of_the_previous_version_opens(app):
    """0.16.0: таблицы с номером схемы ещё нет."""
    with app.app_context():
        store.save_trip(None, {"name_hy": "Արագած", "image": ""})
        store.book(store.trips()[0]["id"], name="Ani", phone="094112233", seats=2, first_time=False)
    with closing(db.connect(app.config["DATABASE"])) as conn:
        conn.executescript(BEFORE_0_19)
        conn.execute("DROP TABLE schema_version")
        conn.execute("PRAGMA user_version = 4")
    again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})
    with again.app_context():
        assert db.version(db.get()) == db.VERSION
        assert [item["phone"] for item in store.bookings()] == ["094112233"]
        assert store.trips()[0]["booked"] == 2


@pytest.mark.parametrize(
    "change",
    [
        {"name_ru": "Сис"},
        {"held": 9},
        {"hidden": 1},
        {"date_to": "2027-09-22"},
        {"capacity": 20},
        {"booked": True},
    ],
    ids=lambda change: next(iter(change)),
)
def test_sample_the_club_works_with_stays(app, change):
    old_database(app, **change)
    with app.app_context():
        [trip] = store.trips()
        assert len(store.bookings()) == ("booked" in change)
        assert all(trip[field] == value for field, value in change.items() if field != "booked")
    assert trip["peak"] == 1 and "peak_x" not in trip, (
        "гора остаётся на рисунке, место ей теперь считает сайт"
    )
    answer = app.test_client().get(f"/static/{trip['image']}")
    assert answer.status_code == 200, "вместо удалённого рисунка есть другой"


def settings(app):
    with app.app_context():
        return store.settings()
