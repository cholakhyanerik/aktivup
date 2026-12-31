"""Рассказ о клубе на главной: клуб сам меняет его текст и фото в /admin/story."""

import io
import re

import pytest
from conftest import Browser, photos, picture

from aktivup import i18n, store

MULTIPART = {"content_type": "multipart/form-data"}
STORY = {
    f"{field}_{lang}": f"{field} on the page in {lang}"
    for field in ("title", "lead", "text")
    for lang in i18n.LANGS
}


def section(visitor, lang="hy"):
    """Часть главной страницы, про которую весь этот файл."""
    visitor.get(f"/lang/{lang}")
    return re.search(r'<section class="club">.*?</section>', visitor.html("/"), re.DOTALL)[0]


def pictures(page):
    return re.findall(r'<img [^>]*src="([^"]+)"', page)


@pytest.mark.parametrize("lang", i18n.LANGS)
def test_until_the_club_changes_it_the_usual_text_stays(club, visitor, lang):
    t, page = i18n.texts(lang), section(visitor, lang)
    form = club.html("/admin/story")
    assert all(t[key] in page and t[key] in form for key in ("cH", "cP1", "cP2"))


def test_club_changes_the_text_in_every_language(club, visitor):
    assert i18n.texts("hy")["adm"]["saved"] in club.post("/admin/story", STORY).get_data(as_text=True)
    for lang in i18n.LANGS:
        page = section(visitor, lang)
        assert all(STORY[f"{field}_{lang}"] in page for field in ("title", "lead", "text"))
        assert not any(i18n.texts(lang)[key] in page for key in ("cP1", "cP2"))
        assert "https://wa.me/" in page, "кнопки остаются на месте"
    assert all(text in club.html("/admin/story") for text in STORY.values())


def test_small_text_can_be_empty(club, visitor):
    club.post("/admin/story", STORY | {"text_ru": ""})
    assert section(visitor, "ru").count("<p") == 1, "ни пустого абзаца, ни текста на другом языке"
    assert section(visitor, "en").count("<p") == 2


@pytest.mark.parametrize("field", ["title_ru", "lead_en"])
def test_title_and_main_text_are_needed_in_every_language(app, club, visitor, field):
    before = section(visitor)
    answer = club.post("/admin/story", STORY | {field: " ", "image": picture()}, **MULTIPART)
    page, nw = answer.get_data(as_text=True), i18n.texts("hy")["nw"]
    assert answer.status_code == 422 and STORY["text_hy"] in page, "написанное остаётся в форме"
    assert nw["need_title" if field == "title_ru" else "need_text"] in page and nw["again"] in page
    first = re.search(r'<(?:input|textarea) [^>]*name="(\w+)"[^>]* autofocus', page)[1]
    assert first == field, "курсор в пустом поле, а не в поле для фото"
    assert section(visitor) == before and photos(app) == []


def test_text_is_only_text(club, visitor):
    club.post("/admin/story", STORY | {"lead_hy": "<script>alert(1)</script>"})
    page = section(visitor)
    assert "<script" not in page and "&lt;script&gt;" in page


def test_own_photo_does_not_depend_on_the_gallery(app, club, visitor):
    assert pictures(section(visitor)) == ["/static/img/icon.svg"], "сначала это второе фото галереи"
    club.post("/admin/story", STORY | {"image": picture()}, **MULTIPART)
    [own] = pictures(section(visitor))
    assert own.startswith("/uploads/") and own not in visitor.html("/gallery")
    club.post("/admin/photos/2", {"action": "first"})
    club.post("/admin/photos/1", {"action": "delete"})
    club.post("/admin/story", STORY)  # правка текста фото не трогает
    assert pictures(section(visitor)) == [own] and visitor.get(own).status_code == 200


def test_only_what_was_changed_is_saved(app, club):
    """Обычный текст остаётся за сайтом: клуб добавил фото, и исправленный потом перевод он тоже увидит."""
    with app.app_context():
        usual = {field: value for field, value in store.story().items() if field != "image"}
    club.post("/admin/story", usual | {"title_en": "We", "image": picture()}, **MULTIPART)
    with app.app_context():
        saved = {key for key in store.settings() if key.startswith("story_")}
    assert saved == {"story_title_en", "story_image"}


def test_editing_the_text_keeps_a_photo_added_meanwhile(app, club, visitor, meanwhile):
    club.post("/admin/story", STORY | {"image": picture()}, **MULTIPART)
    other = Browser(app)
    other.login()
    meanwhile(other.post, "/admin/story", STORY | {"image": picture()}, **MULTIPART)
    club.post("/admin/story", STORY | {"lead_hy": "Նոր տեքստ"})
    [file], page = photos(app), section(visitor)
    assert "Նոր տեքստ" in page and pictures(page) == [f"/uploads/{file.name}"]


def test_old_photo_leaves_the_disk(app, club, visitor):
    club.post("/admin/story", STORY | {"image": picture()}, **MULTIPART)
    [first] = photos(app)
    club.post("/admin/story", STORY | {"image": picture()}, **MULTIPART)
    [second] = photos(app)
    assert first != second
    club.post("/admin/story", STORY | {"no_image": "1"})
    assert [*app.config["UPLOADS"].iterdir()] == []
    assert pictures(section(visitor)) == ["/static/img/icon.svg"]


@pytest.mark.parametrize("url", ["/admin/story", "/admin/news/new"])
def test_wish_to_remove_the_photo_survives_an_error(club, url):
    news = {"title_hy": "Ձմեռ", "text_hy": "Բացում ենք եղանակը։"}
    club.post(url, (STORY if "story" in url else news) | {"image": picture()}, **MULTIPART)
    if "news" in url:
        url = re.search(r"/admin/news/[0-9a-f]{8}", club.html("/admin/news"))[0]
    tick = r'name="no_image" value="1"( checked)?>'
    assert re.search(tick, club.html(url))[1] is None
    page = club.post(url, STORY | {"title_hy": "", "no_image": "1"}).get_data(as_text=True)
    assert re.search(tick, page)[1]


def test_gallery_does_not_offer_a_place_that_is_taken(club):
    a = i18n.texts("hy")["adm"]
    club.post("/admin/photos", {"photos": picture()}, **MULTIPART)
    page = club.html("/admin/photos")
    assert a["place2"] in page and 'value="second"' in page
    club.post("/admin/story", STORY | {"image": picture()}, **MULTIPART)
    page = club.html("/admin/photos")
    assert a["place1"] in page and a["photos_help_one"] in page
    assert a["place2"] not in page and 'value="second"' not in page


def test_not_a_picture(app, club, visitor):
    answer = club.post("/admin/story", STORY | {"image": (io.BytesIO(b"<svg/>"), "x.png")}, **MULTIPART)
    assert answer.status_code == 422
    assert i18n.texts("hy")["adm"]["badimage"] in answer.get_data(as_text=True)
    assert STORY["lead_hy"] not in section(visitor) and photos(app) == []


def test_only_the_club_changes_it(app, visitor, helper):
    before = section(visitor)
    for browser in visitor, helper:
        assert browser.post("/admin/story", STORY, follow=False).location == "/admin/login"
    assert section(visitor) == before


def test_site_without_photos(empty_app, club):
    with empty_app.app_context():
        for photo in store.photos():
            store.delete_photo(photo["id"])
    assert i18n.texts("hy")["story"]["no_photo"] in club.html("/admin/story")
    assert pictures(section(club)) == []
