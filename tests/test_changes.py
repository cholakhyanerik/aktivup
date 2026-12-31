"""Что нового на сайте: после обновления окно открывается само, один раз и на языке человека."""

import re
from pathlib import Path

import pytest

import aktivup
from aktivup import i18n

NEWEST = i18n.changes()[0]
CHANGELOG = (Path(__file__).parents[1] / "CHANGELOG.md").read_text(encoding="utf-8")


def opens(browser, url="/"):
    return "data-fresh" in browser.get(url).get_data(as_text=True)


def known(browser):
    """О каком обновлении человек уже знает."""
    cookie = browser.http.get_cookie("changes")
    return cookie and cookie.value


def test_newcomer_is_not_told_what_has_changed(visitor):
    assert not opens(visitor) and known(visitor) == NEWEST["version"]
    assert not opens(visitor, "/hikes")


@pytest.mark.parametrize("first", ["/book", "/lang/ru", "/events/login", "/none"])
def test_newcomer_may_start_from_any_page(visitor, first):
    """Форма брони и выбор языка начинают сессию, но давним гостем человек от этого не стал."""
    visitor.get(first)
    assert not opens(visitor)


@pytest.mark.parametrize("url", ["/", "/hikes", "/trip/sis", "/news", "/gallery"])
def test_after_an_update_it_opens_once(visitor, url):
    visitor.http.set_cookie("changes", "0.9.0")
    assert opens(visitor, url) and known(visitor) == NEWEST["version"]
    assert not opens(visitor, url)


def test_those_who_came_before_this_window_see_it_too(visitor):
    with visitor.http.session_transaction() as session:
        session["lang"] = "ru"
    assert opens(visitor) and not opens(visitor)


def test_it_waits_while_a_person_is_busy(club, helper):
    for browser, pages in (club, ["/book", "/admin/", "/none"]), (helper, ["/book", "/events/"]):
        browser.http.set_cookie("changes", "0.9.0")
        assert not any(opens(browser, url) for url in pages) and known(browser) == "0.9.0"
        assert opens(browser)


@pytest.mark.parametrize("lang", i18n.LANGS)
def test_button_opens_it_on_every_page_in_the_language_of_the_site(club, lang):
    club.get(f"/lang/{lang}")
    for url in ("/", "/book", "/admin/"):
        page = club.html(url)
        window = page[page.index('id="changes"') :]
        assert 'popovertarget="changes">' + i18n.texts(lang)["changes"]["title"] in page
        assert i18n.full_date(NEWEST["day"], lang) in window
        for code in i18n.LANGS:
            assert (NEWEST["added"][0][code] in window) == (code == lang)


def test_it_does_not_cover_a_new_request(visitor):
    visitor.http.set_cookie("changes", "0.9.0")
    form = {"trip": "sis", "name": "Ani", "phone": "094 112233", "seats": 1}
    page = visitor.post("/book", form)
    assert page.request.path.startswith("/request/") and "data-fresh" not in page.get_data(as_text=True)
    assert known(visitor) == "0.9.0" and opens(visitor)


def test_script_opens_what_the_server_has_marked():
    """Сервер уже записал, что человек всё видел: не откроет скрипт, не узнает никто."""
    script = (Path(aktivup.__file__).parent / "static/js/site.js").read_text(encoding="utf-8")
    assert "if ('fresh' in changes.dataset) changes.showPopover?.();" in script


def test_only_pages_bring_the_cookie(visitor):
    assert "Set-Cookie" not in visitor.get("/calendar.ics").headers
    [cookie] = visitor.get("/").headers.getlist("Set-Cookie")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Max-Age=31536000" in cookie


def test_file_follows_the_changelog():
    """Версии и дни те же, что в CHANGELOG.md. Окно короткое: старое живёт только там."""
    ours = [(change["version"], change["day"]) for change in i18n.changes()]
    theirs = re.findall(r"^## (\S+) - (\S+)$", CHANGELOG, re.MULTILINE)
    assert 1 <= len(ours) <= 5 and ours == [entry for entry in theirs if entry in ours]


@pytest.mark.parametrize("change", i18n.changes(), ids=lambda change: change["version"])
def test_every_line_is_in_three_languages(change):
    kinds = change.keys() - {"version", "day"}
    assert kinds and kinds <= {"added", "changed", "fixed"}
    for line in (line for kind in kinds for line in change[kind]):
        assert line.keys() == set(i18n.LANGS) and all(0 < len(text) <= 200 for text in line.values()), line
