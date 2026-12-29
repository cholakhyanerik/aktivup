"""Имена и телефоны стираются через срок, который задал клуб."""

import re
from datetime import date, timedelta

import pytest

from aktivup import db, i18n, store

ANI = {"trip": "elbrus", "name": "Անի Թեստ", "phone": "094112233", "seats": "2"}


@pytest.fixture
def travel(monkeypatch):
    """Переводит сайт на другой день."""
    return lambda day: monkeypatch.setattr(store, "today", lambda: day)


@pytest.fixture
def keep(club):
    def save(days):
        return club.post("/admin/settings/keep", {"keep_days": days}).get_data(as_text=True)

    return save


@pytest.fixture
def trip_end(app):
    with app.app_context():
        return date.fromisoformat(store.trip("elbrus")["date_to"])


def on_disk(app):
    return b"".join(file.read_bytes() for file in app.config["DATA_DIR"].glob("aktivup.db*"))


def test_name_and_phone_disappear_on_time(app, visitor, rows, keep, travel, trip_end):
    keep("30")
    visitor.post("/book", ANI)
    assert ANI["name"].encode() in on_disk(app)

    travel(trip_end + timedelta(days=29))
    visitor.get("/")
    assert rows()[0]["name"] == ANI["name"]

    travel(trip_end + timedelta(days=30))
    visitor.get("/")
    [item] = rows()
    assert (item["name"], item["phone"], item["seats"], item["status"]) == ("", "", 2, "new")
    assert ANI["name"].encode() not in on_disk(app) and ANI["phone"].encode() not in on_disk(app)


def test_request_deleted_by_the_club_leaves_no_trace(app, club, visitor, rows):
    visitor.post("/book", ANI)
    club.post(f"/admin/bookings/{rows()[0]['id']}/delete")
    assert rows() == [] and ANI["name"].encode() not in on_disk(app)


def test_nothing_is_deleted_until_the_club_decides(visitor, rows, travel, trip_end):
    visitor.post("/book", ANI)
    travel(trip_end + timedelta(days=3000))
    visitor.get("/")
    assert rows()[0]["name"] == ANI["name"]


def test_new_period_works_at_once_for_past_trips(visitor, rows, keep, travel, trip_end):
    visitor.post("/book", ANI)
    travel(trip_end + timedelta(days=100))
    visitor.get("/")
    keep("30")
    assert rows()[0]["name"] == ""


def test_trip_without_a_date_counts_from_the_request(visitor, rows, keep, travel):
    keep("30")
    booked = store.today()
    visitor.post("/book", ANI | {"trip": "weekly"})
    for days, name in ((29, ANI["name"]), (30, "")):
        travel(booked + timedelta(days=days))
        visitor.get("/")
        assert rows()[0]["name"] == name


def test_queue_does_not_wait_for_someone_without_a_phone(visitor, rows, keep, travel, trip_end):
    keep("30")
    visitor.post("/book", ANI | {"trip": "kazbek"})
    assert rows()[0]["status"] == "wait"
    travel(trip_end + timedelta(days=400))
    visitor.get("/")
    assert rows()[0]["status"] == "off"


def test_pages_of_an_old_request_still_open(club, visitor, rows, keep, travel, trip_end):
    keep("30")
    visitor.post("/book", ANI)
    travel(trip_end + timedelta(days=30))
    erased = i18n.texts("hy")["erased"]
    page = visitor.html(f"/request/{rows()[0]['token']}")
    assert erased in page and 'id="message"' not in page and "/cancel" not in page
    assert i18n.texts("hy")["pay_after"] not in page
    page = club.html("/admin/")
    assert erased in page and 'href="https://wa.me/?' not in page and rows()[0]["code"] in page
    assert '<option value="wait"' not in page, "писать некому, в очередь не вернуть"


@pytest.mark.parametrize("bad", ["0", "-5", "6", "abc", "3651", "1e3"])
def test_wrong_period_changes_nothing(app, keep, bad):
    keep("30")
    page = keep(bad)
    assert i18n.texts("hy")["adm"]["badkeep"].format(min=7, max=3650) in page
    assert 'name="keep_days" type="number" value="30"' in page
    keep("")
    with app.app_context():
        assert store.keep_days() is None


@pytest.mark.parametrize("lang, days", [("hy", "30\u00a0օր"), ("ru", "30\u00a0дней"), ("en", "30\u00a0days")])
def test_form_names_the_period(visitor, keep, lang, days):
    keep("30")
    visitor.get(f"/lang/{lang}")
    texts = i18n.texts(lang)
    for trip, key in (("elbrus", "keep_trip"), ("weekly", "keep_weekly")):
        [form] = re.findall(r'<form class="order".*?</form>', visitor.html(f"/book?trip={trip}"), re.DOTALL)
        assert texts[key].format(days=days) in form and texts["keep"] not in form


def test_period_is_only_for_the_club_and_apart_from_other_settings(app, club, visitor, keep):
    keep("30")
    visitor.post("/admin/settings/keep", {"keep_days": "7"})
    club.post(
        "/admin/settings", {"whatsapp": "055 123456", "instagram": "aktivup", "payment": "", "keep_days": "7"}
    )
    with app.app_context():
        assert store.keep_days() == 30


def test_wrong_year_in_the_trip_does_not_erase_people(app, club, visitor, rows, keep, travel):
    keep("30")
    visitor.post("/book", ANI)
    last_year = (store.today() - timedelta(days=300)).isoformat()
    form = {"name_hy": "Էլբրուս", "date_from": last_year, "date_to": last_year}
    page = club.post("/admin/trips/elbrus", form)
    assert page.status_code == 422 and i18n.texts("hy")["ev"]["past_date"] in page.get_data(as_text=True)

    with app.app_context():  # даже если дата в базе неверная, срок не начинается раньше заявки
        db.update(db.get(), "trips", "elbrus", {"date_from": last_year, "date_to": last_year})
    travel(store.today() + timedelta(days=29))
    visitor.get("/")
    assert rows()[0]["name"] == ANI["name"]


@pytest.mark.parametrize("before, after", [("wait", "ok"), ("wait", "wait"), ("new", "wait")])
def test_erased_request_cannot_take_a_seat_again(app, club, visitor, rows, keep, travel, before, after):
    """Клуб нажал кнопку на странице, открытой ещё вчера."""
    keep("30")
    visitor.post("/book", ANI | {"trip": "weekly"})
    with app.app_context():
        store.set_status(rows()[0]["id"], before)
    travel(store.today() + timedelta(days=30))
    club.post(f"/admin/bookings/{rows()[0]['id']}", {"status": after})
    assert rows()[0]["phone"] == "" and rows()[0]["status"] == ("off" if before == "wait" else "new")
