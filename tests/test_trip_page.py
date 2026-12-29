"""Что взять с собой и как заплатить: ответы клуба на страницах."""

import re
from datetime import timedelta
from urllib.parse import unquote

import pytest

from aktivup import i18n, store

ANI = {"trip": "elbrus", "name": "Ani", "phone": "094112233", "seats": "2"}
SIS = {"name_hy": "Սիս", "kind": "climb", "country": "am"}


def things(page):
    [found] = re.findall(r'<ul class="pack">(.*?)</ul>', page, re.DOTALL)
    return re.findall(r"<input type=\"checkbox\">([^<]+)</label>", found)


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
def test_usual_things_are_on_every_trip(visitor, lang):
    visitor.get(f"/lang/{lang}")
    *usual, passport = i18n.texts(lang)["items"].values()
    assert len(usual) == 5 and things(visitor.html("/trip/weekly")) == usual
    assert things(visitor.html("/trip/sis")) == [*usual, passport], "паспорт нужен только за границей"


def test_club_adds_its_own_things(club, visitor):
    before = things(visitor.html("/trip/weekly"))
    pasted = "- Կատուներ\r\n\r\n• Սաղավարտ <b>\r\n -- \r\n\t\r\n\u00a0\r\n— Պարան\r\n-10°C քնապարկ"
    club.post("/admin/trips/sis", SIS | {"pack": pasted})
    page = visitor.html("/trip/sis")
    assert things(page) == [*before, "Կատուներ", "Սաղավարտ &lt;b&gt;", "Պարան", "-10°C քնապարկ"]
    assert i18n.texts("hy")["packP"] not in page and ">Կատուներ\n" in club.html("/admin/trips/sis")


def test_helper_writes_things_too_and_repeats_them(app, helper, visitor):
    day = (store.today() + timedelta(days=9)).isoformat()
    event = {"title": "Արագած", "date_from": day, "country": "am", "kind": "day", "pack": "Լապտեր"}
    helper.post("/events/new", event)
    with app.app_context():
        [trip] = [trip for trip in store.trips() if trip["author_id"]]
    assert things(visitor.html(f"/trip/{trip['id']}"))[-1] == "Լապտեր"
    assert ">Լապտեր</textarea>" in helper.html(f"/events/new?from={trip['id']}")


def reply(club):
    return unquote(re.search(r'href="https://wa\.me/37494112233\?text=([^"]+)"', club.html("/admin/"))[1])


@pytest.mark.parametrize("lang", ["hy", "ru", "en"])
def test_cash_or_transfer_without_bank_details(club, visitor, lang):
    for browser in (club, visitor):
        browser.get(f"/lang/{lang}")
    t = i18n.texts(lang)
    assert t["pay_ways"] in visitor.html("/book?trip=elbrus") and t["pay_ways"] not in visitor.html(
        "/book?trip=sis"
    )
    assert f"{t['pay_after']} {t['pay_ways']}" in (page := visitor.post("/book", ANI)).text
    club.post("/admin/bookings/1", {"status": "ok"})
    assert t["adm"]["m_pay"] in reply(club)
    confirmed = visitor.html(page.request.path)
    assert t["pay_ways"] in confirmed and t["pay_after"] not in confirmed


def test_words_of_the_club_about_payment_replace_the_usual_ones(club, visitor):
    t = i18n.texts("hy")
    club.post("/admin/settings", {"payment": "Միայն կանխիկ"})
    page = visitor.post("/book", ANI).text
    assert "Միայն կանխիկ" in page and t["pay_ways"] not in page
    form = visitor.html("/book?trip=elbrus")
    assert "Միայն կանխիկ" not in form, "вдруг там реквизиты: их видит только тот, кто отправил заявку"
    assert t["pay_after"] in form and t["pay_ways"] not in form
    club.post("/admin/bookings/1", {"status": "ok"})
    assert reply(club).endswith("Միայն կանխիկ") and t["adm"]["m_pay"] not in reply(club)


def test_no_word_about_payment_when_there_is_no_price(club, visitor):
    visitor.post("/book", ANI | {"trip": "sis"})
    club.post("/admin/bookings/1", {"status": "ok"})
    assert i18n.texts("hy")["adm"]["m_pay"] not in reply(club)
