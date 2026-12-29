"""Релиз начинается с пустого сайта: клуб сам добавляет походы, фото и новости в /admin."""

import re
from datetime import timedelta

import pytest
from conftest import picture

from aktivup import create_app, i18n, store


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


def test_site_starts_when_the_database_is_read_only(app):
    """После сбоя Linux оставляет диск только для чтения: страницы и копия данных всё равно нужны."""
    file = app.config["DATABASE"]
    file.chmod(0o444)
    try:
        again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})
        assert again.test_client().get("/").status_code == 200
    finally:
        file.chmod(0o600)


def test_pictures_of_old_databases_are_still_here(visitor):
    """До версии 0.13.0 сайт создавался с примерами, и старые базы помнят эти файлы. Удалить с AKT-56."""
    names = [f"trip-{name}.svg" for name in ("damavand", "elbrus", "kazbegi", "kazbek", "lycian", "sis")]
    for name in (*names, "lake.jpg", "sunset.jpg"):
        assert visitor.get(f"/static/img/{name}").status_code == 200, name


def settings(app):
    with app.app_context():
        return store.settings()
