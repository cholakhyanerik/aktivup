"""Письма клубу о заявках. Почты Cloudflare здесь нет: письма складываем в список."""

import asyncio
import re
from datetime import timedelta

import pytest
from conftest import Browser

from aktivup import create_app, db, i18n, store
from aktivup.letters import MOST, Letters

MAIL = "club@example.com"
ANI = {"trip": "elbrus", "name": "Ani Secret", "phone": "094112233", "seats": "2"}
TEXTS = i18n.texts("hy")["mail"]


class Refused(Exception):
    """В Cloudflare здесь JsException."""


class Post:
    """Почта и то, что worker/entry.py делает после каждой формы."""

    def __init__(self, app):
        self.sent, self.tries, self.broken, self.during = [], 0, False, None
        self.letters = app.config["LETTERS"] = Letters(app, self.send, Refused)

    async def send(self, address, subject, text):
        self.tries += 1
        if self.broken:
            raise Refused(f"E_RECIPIENT_NOT_ALLOWED {address}")
        await asyncio.sleep(0)
        if self.during:
            self.during()
        self.sent.append((address, subject, text))

    def deliver(self, urgent=False):
        """Что ушло в этот раз."""
        before = len(self.sent)
        self.fine = asyncio.run(self.letters.deliver(urgent=urgent))
        return self.sent[before:]


@pytest.fixture
def post(app, club):
    post = Post(app)
    club.post("/admin/settings/mail", {"mail": MAIL})
    [(address, subject, text)] = post.deliver()
    assert (address, subject) == (MAIL, TEXTS["hello"]) and "http://localhost/admin/" in text
    return post


def test_club_learns_about_a_request_that_nobody_sent(post, visitor, rows):
    visitor.post("/book", ANI)
    [(address, subject, text)] = post.deliver()
    [item] = rows()
    assert address == MAIL and subject.startswith(f"{TEXTS['new']}՝ Elbrus")
    assert item["code"] in text and "http://localhost/admin/#b1" in text
    assert post.deliver() == [], "второй раз об этом не пишем"


def test_letter_has_no_personal_data(post, visitor):
    visitor.post("/book", ANI)
    [letter] = post.deliver()
    inside = " ".join(letter)
    assert "Secret" not in inside and "112233" not in re.sub(r"\D", "", inside)
    assert "/request/" not in inside


def test_queue_and_cancellation(post, visitor, club):
    visitor.post("/book", ANI | {"seats": "5"})
    link = visitor.post("/book", ANI).request.path
    [(_, subject, text)] = post.deliver()
    assert subject == TEXTS["many"].format(n=2) and TEXTS["new"] in text and TEXTS["wait"] in text
    for _ in range(2):  # второе нажатие клубу не новость
        visitor.post(f"{link}/cancel")
    [(_, subject, _)] = post.deliver()
    assert subject.startswith(TEXTS["off"])
    visitor.post(f"{link}/cancel")
    assert post.deliver() == []


def test_club_does_not_write_to_itself(post, visitor, club):
    club.post("/admin/bookings", ANI)
    visitor.post("/book", ANI)
    club.post("/admin/bookings/2", {"status": "ok"})  # клуб ответил раньше, чем ушло письмо
    assert post.deliver() == []


def test_letter_that_failed_goes_out_later(post, visitor, club, caplog):
    post.broken = True
    visitor.post("/book", ANI)
    assert post.deliver() == [] and not post.fine
    assert "E_RECIPIENT_NOT_ALLOWED" in caplog.text and MAIL not in caplog.text
    tries = post.tries
    assert post.deliver() == [] and not post.fine and post.tries == tries, "сразу не повторяем"
    stuck = TEXTS["stuck"].format(mail=MAIL)
    assert stuck in club.html("/admin/") and TEXTS["failed"] in club.html("/admin/settings")
    post.broken = False
    visitor.post("/book", ANI | {"trip": "sis"})
    [(_, _, text)] = post.deliver(urgent=True)
    assert "#b1" in text and "#b2" in text and post.fine
    assert stuck not in club.html("/admin/")


def test_cancellation_during_sending_is_not_lost(post, visitor):
    link = visitor.post("/book", ANI).request.path

    def cancel():
        post.during = None
        visitor.post(f"{link}/cancel")

    post.during = cancel
    assert [subject.split("՝")[0] for _, subject, _ in post.deliver()] == [TEXTS["new"], TEXTS["off"]]


def test_new_request_with_the_number_of_a_deleted_one_is_not_lost(app, post, visitor, club, rows):
    def replace():
        post.during = None
        club.post("/admin/bookings/1/delete")
        visitor.post("/book", ANI | {"trip": "sis"})

    visitor.post("/book", ANI)
    post.during = replace
    assert ["Elbrus" in subject for _, subject, _ in post.deliver()] == [True, False]
    assert [item["id"] for item in rows()] == [1], "номер тот же, а человек другой"


def test_two_requests_at_once_give_one_letter(post, visitor):
    async def both():
        await asyncio.gather(post.letters.deliver(), post.letters.deliver())

    visitor.post("/book", ANI)
    asyncio.run(both())
    assert len(post.sent) == 2, "пробное и одно о заявке"


def test_corrected_address_gets_what_the_wrong_one_missed(app, club, visitor):
    post = Post(app)
    visitor.post("/book", ANI | {"trip": "sis"})  # до того, как клуб включил письма: он её уже видел
    post.broken = True
    club.post("/admin/settings/mail", {"mail": "clab@example.com"})
    assert post.deliver() == []
    assert TEXTS["stuck"].format(mail="clab@example.com") in club.html("/admin/")
    visitor.post("/book", ANI)
    post.broken = False
    club.post("/admin/settings/mail", {"mail": MAIL})
    hello, letter = post.deliver(urgent=True)
    assert hello[:2] == (MAIL, TEXTS["hello"])
    assert letter[0] == MAIL and "#b2" in letter[2] and "#b1" not in letter[2]


def test_letters_can_be_turned_off(post, visitor, club):
    club.post("/admin/settings/mail", {"mail": ""})
    visitor.post("/book", ANI)
    assert post.deliver() == [] and post.fine
    club.post("/admin/settings/mail", {"mail": MAIL})
    assert [subject for _, subject, _ in post.deliver()] == [TEXTS["hello"]]


@pytest.mark.parametrize(
    "wrong", ["club", "club@example", "a@b.am, c@d.am", "a b@c.am", "a@b.am\nBcc: c@d.am"]
)
def test_wrong_address_is_refused(post, club, wrong):
    answer = club.post("/admin/settings/mail", {"mail": wrong})
    assert answer.status_code == 422 and TEXTS["bad"] in answer.text
    assert f'value="{wrong}"' in answer.text and 'aria-describedby="e-mail s-mail h-mail"' in answer.text
    assert f'value="{MAIL}"' in club.html("/admin/settings"), "прежний адрес работает дальше"
    assert club.get("/admin/settings/mail").location == "/admin/settings#f-mail"


def test_only_the_club_changes_the_address(post, visitor, helper):
    for browser in visitor, helper:
        browser.post("/admin/settings/mail", {"mail": "thief@example.com"})
    with visitor.http.application.app_context():
        assert store.settings()["mail"] == MAIL


def test_forged_host_does_not_get_into_the_letter(post, visitor):
    evil = {"base_url": "http://evil.example"}
    page = visitor.get("/book", **evil).get_data(as_text=True)
    key = re.search(r'name="csrf" value="([^"]+)"', page)[1]
    assert visitor.http.post("/book", data=ANI | {"csrf": key}, **evil).status_code == 303
    [(_, _, text)] = post.deliver()
    assert "evil.example" not in text and "http://localhost/admin/#b1" in text


def test_helper_cannot_write_into_the_letter(post, helper, visitor, rows):
    day = (store.today() + timedelta(days=9)).isoformat()
    event = {"title": "Lake\n\nBcc: x\x00\x08 evil", "date_from": day, "kind": "day", "country": "am"}
    helper.post("/events/new", event)
    with visitor.http.application.app_context():
        [trip] = store.trips_by(1)
    visitor.post("/book", ANI | {"trip": trip["id"]})
    [(_, subject, text)] = post.deliver()
    assert "Lake Bcc: x evil" in subject and subject.isprintable()
    assert text.splitlines()[0] == subject


def test_flood_of_requests_is_not_a_flood_of_letters(app, post, club):
    sent = 0
    for number in range(MOST + 5):
        Browser(app).post("/book", ANI | {"trip": "weekly", "name": f"N{number}", "seats": "1"})
        sent += len(post.deliver())
    assert sent == MOST and not post.fine
    assert TEXTS["stuck"].format(mail=MAIL) not in club.html("/admin/"), "письма просто подождут"
    club.post("/admin/settings/mail", {"mail": "new@example.com"})
    assert [subject for _, subject, _ in post.deliver(urgent=True)] == [TEXTS["hello"]]
    with app.app_context():
        db.get().execute("DELETE FROM attempts")  # прошёл час
    [(_, subject, _)] = post.deliver()
    assert subject == TEXTS["many"].format(n=5) and post.fine


def test_letters_come_in_the_language_of_the_club(post, club, visitor):
    club.get("/lang/ru")
    club.post("/admin/settings/mail", {"mail": MAIL})
    visitor.get("/lang/en")
    visitor.post("/book", ANI)
    [(_, subject, _)] = post.deliver()
    assert subject.startswith(i18n.texts("ru")["mail"]["new"])


def test_site_that_cannot_send_does_not_offer_letters(club):
    assert "/admin/settings/mail" not in club.html("/admin/settings")


def test_requests_from_before_the_update_are_not_sent(app, tmp_path, visitor, club, helper):
    visitor.post("/book", ANI)
    with app.app_context():
        db.get().executescript("""ALTER TABLE bookings DROP COLUMN told;
                                  ALTER TABLE helpers DROP COLUMN last_login;
                                  UPDATE schema_version SET version = 6;""")
    for _ in range(2):  # второй запуск ничего не меняет
        again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})
    post, club = Post(again), Browser(again)
    club.login()
    with again.app_context():
        assert store.unsent() == [] and store.bookings()[0]["name"] == "Ani Secret"
        assert store.helpers()[0]["last_login"] is None
    club.post("/admin/settings/mail", {"mail": MAIL})
    assert [subject for _, subject, _ in post.deliver()] == [TEXTS["hello"]]
