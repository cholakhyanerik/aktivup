"""Как сайт выглядит снаружи: ссылка в чате, поиск, шрифты и страницы ошибок."""

import io
import os
import re
import string
import unicodedata
from pathlib import Path
from xml.etree import ElementTree

import pytest
from conftest import Browser, photos, picture
from PIL import Image, ImageFont

import aktivup
from aktivup import i18n, store

STATIC = Path(aktivup.__file__).parent / "static"


def meta(page):
    return dict(re.findall(r'<meta property="og:(\w+)" content="([^"]*)">', page))


def test_link_to_a_trip_shows_its_photo_name_and_dates(club, visitor):
    trip = {
        "name_hy": "Սիս",
        "kind": "climb",
        "country": "tr",
        "date_from": "2027-09-19",
        "date_to": "2027-09-21",
    }
    club.post("/admin/trips/sis", trip | {"image": picture()}, content_type="multipart/form-data")
    card = meta(visitor.html("/trip/sis"))
    assert card["title"] == "Սիս" and card["url"] == "http://localhost/trip/sis"
    assert card["description"].startswith("19–21 սեպտեմբերի 2027 · Թուրքիա")
    assert card["image"].startswith("http://localhost/uploads/")
    assert visitor.get(card["image"]).mimetype == "image/jpeg"


def test_link_to_a_post_shows_its_own_text(club, visitor):
    text = 'Բացում ենք "սեզոնը" <b>։ ' + "ա" * 300
    club.post(
        "/admin/news/new", {"title_hy": "Ձմեռ", "text_hy": text, "title_ru": "Зима", "text_ru": "Открываем."}
    )
    url = re.search(r'href="(/news/\w+)"', visitor.html("/news"))[1]
    card = meta(visitor.html(url))
    assert card["title"] == "Ձմեռ" and card["description"].startswith("Բացում ենք &#34;սեզոնը&#34; &lt;b&gt;")
    assert len(card["description"]) < 230
    visitor.get("/lang/ru")
    assert meta(visitor.html(url))["description"] == "Открываем."


@pytest.mark.parametrize("url", ["/hikes", "/book", "/news", "/trip/sis"])
def test_page_without_a_photo_shows_the_logo(visitor, url):
    """Рисунки SVG чаты не показывают."""
    response = visitor.get(meta(visitor.html(url))["image"])
    assert Image.open(io.BytesIO(response.data)).size == (1200, 630) and len(response.data) < 300_000


def test_heavy_photo_becomes_light_enough_for_a_chat(app, club):
    noise = (
        Image.frombytes("RGB", (2400, 1600), os.urandom(2400 * 1600 * 3))
        .resize((1200, 800))
        .resize((2400, 1600))
    )
    file = io.BytesIO()
    noise.save(file, "PNG")
    file.seek(0)
    club.post("/admin/photos", {"photos": (file, "a.png")}, content_type="multipart/form-data")
    [photo] = photos(app)
    assert photo.stat().st_size <= 300_000 and max(Image.open(photo).size) >= 1024


def test_search_sees_open_pages_only(app, club, visitor):
    app.config["DEMO"] = False
    club.post("/admin/news/new", {"title_hy": "Բաց", "text_hy": "Բաց"})
    club.post("/admin/news/new", {"title_hy": "Փակ", "text_hy": "Փակ", "hidden": "1"})
    club.post("/admin/trips/elbrus", {"name_hy": "Էլբրուս", "kind": "climb", "country": "ru", "hidden": "1"})
    with app.app_context():
        [shown] = [post["id"] for post in store.all_news() if not post["hidden"]]
    assert "Sitemap: http://localhost/sitemap.xml" in visitor.html("/robots.txt")
    pages = [
        item.text.removeprefix("http://localhost")
        for item in ElementTree.fromstring(visitor.html("/sitemap.xml")).iter()
        if item.tag.endswith("loc")
    ]
    trips = [f"/trip/{name}" for name in ("weekly", "annapurna", "kazbek", "sis")]
    assert pages == ["/", "/hikes", "/book", "/news", "/gallery", *trips, f"/news/{shown}"]
    assert all(visitor.get(page).status_code == 200 for page in pages)


def test_demo_site_is_closed_for_search(visitor):
    assert visitor.html("/robots.txt") == "User-agent: *\nDisallow: /\n"
    assert visitor.get("/sitemap.xml").status_code == 404


def test_fonts_are_on_the_site(visitor):
    page, css = visitor.html("/"), (STATIC / "css/site.css").read_text(encoding="utf-8")
    named = set(re.findall(r"url\(\.\./fonts/([^)]+)\)", css))
    assert named == {file.name for file in (STATIC / "fonts").glob("*.woff2")}
    asked = set(re.findall(r'rel="preload" href="/static/fonts/([^"]+)"', page))
    assert asked == {"google-sans-latin-6.woff2", "google-sans-armenian-6.woff2"} and asked <= named
    assert visitor.get("/static/fonts/google-sans-latin-6.woff2").cache_control.max_age == 31536000
    for css_url in ("/static/css/site.css", "/static/fonts/../css/site.css"):
        assert visitor.get(css_url).cache_control.max_age is None, "стили меняются без нового имени"
    assert "//fonts." not in page + css


def test_whole_site_has_one_font():
    files = [STATIC / "css/site.css", *(STATIC.parent / "templates").rglob("*.html")]
    text = "\n".join(file.read_text(encoding="utf-8") for file in files)
    fonts = re.findall(r"\bfont(?:-family)?: *([^;}]+)", text)
    assert (
        len(fonts) > 5 and [font for font in fonts if "'Google Sans'" not in font and font != "inherit"] == []
    )
    assert "monospace" not in text and "font-stretch" not in text


def test_font_has_every_letter_of_the_site():
    """Иначе одна буква в слове показалась бы другим шрифтом."""

    def inside(code: int, ranges: str) -> bool:
        ends = ([int(end, 16) for end in part.strip(" U+").split("-")] for part in ranges.split(","))
        return any(end[0] <= code <= end[-1] for end in ends)

    css = (STATIC / "css/site.css").read_text(encoding="utf-8")
    faces = re.findall(r"@font-face {.+fonts/([^)]+)\).+unicode-range: ([^;]+);", css)
    fonts = {
        file: ImageFont.truetype(STATIC / "fonts" / file, 40, layout_engine=ImageFont.Layout.BASIC)
        for file, _ in faces
    }
    empty = {file: bytes(font.getmask("\U0010fffe")) for file, font in fonts.items()}
    files = [*(STATIC.parent / "locales").glob("*.json"), *(STATIC.parent / "templates").rglob("*.html")]
    letters = set("".join(file.read_text(encoding="utf-8") for file in files) + string.printable + "֏№−×")
    seen = {letter for letter in letters if unicodedata.category(letter)[0] not in "CZ"}  # без невидимых
    missing = []
    for letter in seen:
        # как в браузере: если буква обещана в нескольких файлах, он берёт последний
        file = next((file for file, ranges in reversed(faces) if inside(ord(letter), ranges)), None)
        if not file or bytes(fonts[file].getmask(letter)) == empty[file]:
            missing.append(letter)
    assert len(faces) == 5 and len(seen) > 200 and missing == []


def test_question_mark_does_not_cover_an_armenian_letter():
    """Место сбора пишут по-армянски, читают и на русской странице. font в body сбросил бы правило до него."""
    css = (STATIC / "css/site.css").read_text(encoding="utf-8")
    body, rule = "\nbody { ", "\nbody, :lang(hy) { font-feature-settings: 'ccmp' 0; }"
    assert rule in css.split(body)[1] and "'Google Sans'" in css.split(body)[1].split("}")[0]


def test_long_word_stays_on_the_page_of_a_trip(club, visitor):
    """«Հանրապետության» в месте сбора прокручивало страницу вбок при ширине 360."""
    css = (STATIC / "css/site.css").read_text(encoding="utf-8")
    assert "overflow-wrap: anywhere" in re.search(r"\.facts\.large dd {([^}]+)}", css)[1]
    club.post("/admin/trips/sis", {"name_hy": "Սիս", "kind": "climb", "country": "tr", "meet": "Garage"})
    assert '<dd class="whole">Garage</dd>' in visitor.html("/trip/sis"), (
        "на телефоне место сбора во всю строку"
    )


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
def test_button_address_opened_by_hand(visitor, lang):
    visitor.get(f"/lang/{lang}")
    response = visitor.get("/admin/logout")
    assert response.status_code == 405 and i18n.texts(lang)["err"]["405"] in response.text
    assert "POST" in response.headers["Allow"]


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
def test_broken_site_says_so_without_the_database(app, lang):
    app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
    visitor = Browser(app)
    visitor.get(f"/lang/{lang}")
    app.config["DATABASE"].write_bytes(b"garbage " * 1000)
    response = visitor.get("/hikes")
    err = i18n.texts(lang)["err"]
    assert response.status_code == 500 and err["500"] in response.text and err["500p"] in response.text
    assert "sqlite" not in response.text.lower() and "Content-Security-Policy" in response.headers


def test_private_link_does_not_get_into_the_log(app, caplog):
    app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
    visitor = Browser(app)
    visitor.get("/")
    app.config["DATABASE"].write_bytes(b"garbage " * 1000)
    assert visitor.get("/request/very-secret").status_code == 500
    assert "Exception on /request/<token> [GET]" in caplog.text and "very-secret" not in caplog.text


def test_huge_picture_is_refused(app, club):
    """Файл в несколько килобайт, а в памяти занял бы больше гигабайта."""
    file = io.BytesIO()
    Image.new("1", (13_000, 13_000)).save(file, "PNG")
    file.seek(0)
    page = club.post("/admin/photos", {"photos": (file, "a.png")}, content_type="multipart/form-data").text
    assert i18n.texts("hy")["adm"]["badimage"] in page and not [*app.config["UPLOADS"].iterdir()]


def test_home_shows_the_latest_news(club, visitor):
    assert 'href="/news/' not in visitor.html("/")
    for n in range(4):
        assert i18n.texts("hy")["nw"]["all"] not in visitor.html("/"), "все новости и так на главной"
        club.post("/admin/news/new", {"title_hy": f"Նորություն {n}", "text_hy": "Տեքստ"})
    assert i18n.texts("hy")["nw"]["all"] in visitor.html("/")
    club.post("/admin/news/new", {"title_hy": "Թաքցված", "text_hy": "Տեքստ", "hidden": "1"})
    assert re.findall(r"Նորություն \d|Թաքցված", visitor.html("/")) == [
        "Նորություն 3",
        "Նորություն 2",
        "Նորություն 1",
    ]


def test_new_year_trip_has_both_years(club, visitor):
    trip = {
        "name_hy": "Սիս",
        "kind": "climb",
        "country": "tr",
        "date_from": "2027-12-30",
        "date_to": "2028-01-03",
    }
    club.post("/admin/trips/sis", trip)
    visitor.get("/lang/ru")
    when = "30 декабря – 3 января 2027–2028"
    assert meta(visitor.html("/trip/sis"))["description"].startswith(when)
    assert when in visitor.html("/book?trip=sis") and "2027–2028" in visitor.html("/hikes")


def test_saved_request_stays_in_front_of_the_club(club, visitor):
    visitor.post("/book", {"trip": "elbrus", "name": "Ani", "phone": "094112233", "seats": "1"})
    answer = club.post("/admin/bookings/1", {"status": "ok", "row": "1"}, follow=False)
    assert answer.location == "/admin/#b1" and 'id="b1"' in club.html("/admin/")


def test_mistake_in_the_form_is_the_first_thing_a_person_reaches(visitor):
    page = visitor.post("/book", {"trip": "elbrus", "name": "", "phone": "1", "seats": "1"}).text
    focused = re.findall(r'<input id="f-(\w+)"[^>]* autofocus', page)
    assert focused == ["name", "phone"], "браузер выберет первое"
