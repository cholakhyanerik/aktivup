import re
from contextlib import ExitStack, closing
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import unquote
from urllib.request import Request, urlopen

import pytest

import aktivup
from aktivup import create_app, i18n, store

ANI = {"trip": "elbrus", "name": "Անի Թեստ", "phone": "094 11 22 33", "seats": "2", "channel": "wa"}


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
@pytest.mark.parametrize(
    "url", ["/", "/hikes", "/hikes?c=ge", "/hikes?c=far", "/book", "/news", "/gallery", "/trip/sis"]
)
def test_pages_open_in_every_language(visitor, url, lang):
    visitor.get(f"/lang/{lang}")
    page = visitor.html(url)
    assert f'<html lang="{lang}">' in page
    assert "https://wa.me/37494807615" in page and "https://ig.me/m/aktivup_hiking_club" in page


@pytest.mark.parametrize("url", ["/", "/trip/sis", "/gallery"])
def test_every_picture_is_in_the_project(visitor, url):
    pictures = set(re.findall(r'src="(/static/img/[^"]+)"', visitor.html(url)))
    assert pictures and all(visitor.get(picture).status_code == 200 for picture in pictures)


def test_policy_allows_only_own_files(visitor):
    policy = (
        "default-src 'self'; style-src 'self'{}; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'self'"
    )
    assert visitor.get("/robots.txt").headers["Content-Security-Policy"] == policy.format("")
    response = visitor.get("/")
    key = re.search(r'<style nonce="([\w-]{22})"', response.text)[1]
    assert response.headers["Content-Security-Policy"] == policy.format(f" 'nonce-{key}'")


@pytest.mark.parametrize(
    ("proxy", "scheme", "expected"),
    [("1", "https", "max-age=31536000"), ("1", "http", None), ("0", "https", None)],
)
def test_https_is_remembered_only_behind_the_proxy(tmp_path, monkeypatch, proxy, scheme, expected):
    monkeypatch.setenv("AKTIVUP_PROXY", proxy)
    http = create_app({"TESTING": True, "DATA_DIR": tmp_path}).test_client()
    for url in ("/", "/trip/none", "/static/css/site.css"):
        response = http.get(url, headers={"X-Forwarded-Proto": scheme})
        assert response.headers.get("Strict-Transport-Security") == expected, url


def test_form_of_many_empty_fields_is_refused(visitor):
    """Разбор такой формы занял бы в сорок раз больше памяти, чем она сама."""
    kind = {"content_type": "application/x-www-form-urlencoded"}
    assert visitor.http.post("/book", data=b"a&" * 300_000, **kind).status_code == 413
    assert visitor.http.post("/book", data=b"a&" * 1000, **kind).status_code == 400, (
        "обычный размер разбираем"
    )


def test_server_passes_what_the_proxy_says(real_server, monkeypatch):
    """Через настоящий waitress: сам он вырезает X-Forwarded-*, и все посетители стали бы одним адресом."""
    seen = {}

    def ask(server):
        app = server.application

        def spy(environ, start_response):
            seen["environ"] = environ
            return app(environ, start_response)

        server.application = spy
        said = {"X-Forwarded-For": "203.0.113.7", "X-Forwarded-Proto": "https"}
        with urlopen(Request(f"http://127.0.0.1:{server.effective_port}/", headers=said), timeout=10) as page:
            seen["headers"] = page.headers

    monkeypatch.setenv("AKTIVUP_PROXY", "1")
    real_server(ask)
    assert seen["environ"]["REMOTE_ADDR"] == "203.0.113.7"
    assert "Strict-Transport-Security" in seen["headers"]


def test_open_connections_do_not_hide_the_site_from_the_check(real_server):
    """Туннель держит соединения после всплеска посетителей, а проверка всегда приходит по новому."""
    answers = []

    def ask(server):
        with ExitStack() as opened:
            for _ in range(110):
                visitor = opened.enter_context(closing(HTTPConnection("127.0.0.1", server.effective_port, 5)))
                visitor.request("GET", "/healthz")
                answers.append(visitor.getresponse().read())

    real_server(ask)
    assert answers == [b"ok\n"] * 110


def test_templates_have_nothing_the_policy_blocks():
    """Шаблоны, а не страницы: так видны и те части, которые появляются только с данными."""
    blocked = re.compile(
        r"""\s(style|on\w+)=|<script(?! src="{{ url_for\('static')|<style(?! nonce="{{ nonce\(\) }}"[ >])"""
    )
    files = list((Path(aktivup.__file__).parent / "templates").rglob("*.html"))
    assert files and [file.name for file in files if blocked.search(file.read_text(encoding="utf-8"))] == []


def test_style_key_matches_the_policy_and_is_new_every_time(visitor):
    keys = set()
    for _ in range(2):
        response = visitor.get("/hikes")
        [key] = set(re.findall(r'<style nonce="([^"]+)"', response.get_data(as_text=True)))
        assert f"'nonce-{key}'" in response.headers["Content-Security-Policy"]
        keys.add(key)
    assert len(keys) == 2


def test_texts_do_not_clash_with_dict_methods(visitor):
    """t.copy в шаблоне отдал бы метод словаря вместо текста."""
    texts = i18n.texts("hy")
    keys = (*texts, *texts["adm"], *texts["ev"], *texts["nw"])
    assert [key for key in keys if hasattr(dict, key)] == ["items"]
    assert "built-in method" not in visitor.post("/book", ANI).get_data(as_text=True)


def test_menu_marks_the_current_page(visitor):
    assert re.search(r'href="/gallery" aria-current="page"', visitor.html("/gallery"))


def test_filter_by_country(visitor):
    page = visitor.html("/hikes?c=ge")
    assert "/trip/kazbek" in page and '<h2><a href="/trip/elbrus"' not in page


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
@pytest.mark.parametrize("trip", ["elbrus", "kazbek"], ids=["free", "full"])
def test_form_says_what_happens_to_personal_data(visitor, trip, lang):
    visitor.get(f"/lang/{lang}")
    [form] = re.findall(r'<form class="order".*?</form>', visitor.html(f"/book?trip={trip}"), re.DOTALL)
    texts = i18n.texts(lang)
    kept = texts["keep_trip"].format(days=i18n.day_count(2, lang))
    assert f"{texts['privacy']} {kept} {texts['copies']}" in form


def test_booking_is_saved_and_takes_seats(visitor, rows):
    page = visitor.post("/book", ANI).get_data(as_text=True)
    [item] = rows()
    assert (item["status"], item["seats"], item["channel"]) == ("new", 2, "wa")
    assert item["code"] in page
    message = unquote(re.search(r"wa\.me/37494807615\?text=([^\"]+)", page)[1])
    assert "Անի Թեստ" in message and item["code"] in message
    visitor.get("/lang/ru")
    assert "Свободно 3 места" in visitor.html("/trip/elbrus").replace("\u00a0", " ")


def test_cannot_take_more_seats_than_left(visitor, rows):
    visitor.post("/book", ANI | {"seats": "4"})
    response = visitor.post("/book", ANI | {"seats": "3"})
    assert response.status_code == 422 and len(rows()) == 1


def test_full_trip_goes_to_the_queue(visitor, rows):
    page = visitor.post("/book", ANI | {"trip": "kazbek"}).get_data(as_text=True)
    assert rows()[0]["status"] == "wait"
    assert "սպասման ցուցակ" in page


@pytest.mark.parametrize("bad", [{"name": ""}, {"phone": "12"}, {"phone": "abc"}, {"trip": "nope"}])
def test_bad_form_is_not_saved(visitor, rows, bad):
    assert visitor.post("/book", ANI | bad).status_code == 422
    assert rows() == []


def test_form_keeps_what_was_typed(visitor):
    assert 'value="Անի Թեստ"' in visitor.post("/book", ANI | {"phone": "1"}).get_data(as_text=True)


def test_bot_trap(visitor, rows):
    visitor.post("/book", ANI | {"website": "http://spam"})
    assert rows() == []


def test_post_without_csrf_is_refused(visitor, rows):
    assert visitor.http.post("/book", data=ANI).status_code == 400
    assert rows() == []


def test_visitor_cancels_and_seats_return(app, visitor, rows):
    link = visitor.post("/book", ANI).request.path
    visitor.post(f"{link}/cancel")
    assert rows()[0]["status"] == "off"
    with app.app_context():
        assert store.trip("elbrus")["free"] == 5


def test_request_page_needs_the_secret_link(visitor):
    assert visitor.get("/request/AU-12345").status_code == 404


def test_name_is_escaped(visitor):
    page = visitor.post("/book", ANI | {"name": "<script>alert(1)</script>"}).get_data(as_text=True)
    assert "<script>alert(1)" not in page


def test_calendar_file(visitor):
    response = visitor.get("/trip/sis.ics")
    text = response.get_data(as_text=True)
    assert response.mimetype == "text/calendar"
    start, end = (re.search(rf"{key};VALUE=DATE:(\d+)", text)[1] for key in ("DTSTART", "DTEND"))
    assert int(end) > int(start)
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert visitor.get("/calendar.ics").get_data(as_text=True).count("BEGIN:VEVENT") == 4


def test_trip_without_a_date_has_no_calendar(visitor):
    assert visitor.get("/trip/weekly.ics").status_code == 404
    assert "calendar.google.com" not in visitor.html("/trip/weekly")


@pytest.mark.parametrize("target", ["//evil.example", "/\\evil.example", "https://evil.example"])
def test_language_switch_never_leaves_the_site(visitor, target):
    assert visitor.get("/lang/ru", query_string={"next": target}).location == "/"


def test_unknown_page(visitor):
    assert visitor.get("/trip/none").status_code == 404
