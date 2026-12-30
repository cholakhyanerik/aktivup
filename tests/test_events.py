import sqlite3
from datetime import timedelta

import pytest
from conftest import BEFORE_0_19, fill, photos, picture

from aktivup import create_app, db, i18n, store


@pytest.fixture
def event():
    day = (store.today() + timedelta(days=9)).isoformat()
    return {
        "title": "Արագած",
        "date_from": day,
        "country": "am",
        "kind": "climb",
        "price": "8000",
        "capacity": "15",
    }


def added(app):
    with app.app_context():
        return [trip for trip in store.trips() if trip["author_id"]]


def test_helper_link_ignores_the_address_a_visitor_sends(request, monkeypatch):
    monkeypatch.setenv("AKTIVUP_PROXY", "1")
    club = request.getfixturevalue("club")
    sent = {"X-Forwarded-Host": "evil.example", "X-Forwarded-Proto": "https"}
    page = club.post("/admin/helpers", {"name": "Karen"}, headers=sent).get_data(as_text=True)
    assert "https://localhost/events/" in page and "evil.example" not in page


def test_helper_adds_an_event(app, helper, visitor, event):
    assert helper.post("/events/new", event).status_code == 200
    page = visitor.html("/hikes")
    assert "Արագած" in page and "8\u00a0000\u00a0֏" in page
    [trip] = added(app)
    assert (trip["author"], trip["date_to"], trip["free"]) == ("Karen", event["date_from"], 15)
    visitor.get("/lang/ru")
    assert "Արագած" in visitor.html(f"/trip/{trip['id']}"), "без перевода показываем то, что есть"


def test_page_is_closed_without_a_code(visitor):
    assert visitor.get("/events/").location == "/events/login"
    visitor.post("/events/login", {"code": "AAAA-BBBB-CCCC"})
    visitor.post("/events/login", {"code": ""})
    assert visitor.get("/events/new").location == "/events/login"


def test_helper_cannot_open_the_club_section(helper):
    for url in ("/admin/", "/admin/trips", "/admin/helpers", "/admin/settings"):
        assert helper.get(url).location == "/admin/login"


def test_helper_sees_no_personal_data(app, helper, visitor, event):
    helper.post("/events/new", event)
    trip_id = added(app)[0]["id"]
    visitor.post("/book", {"trip": trip_id, "name": "Secret Name", "phone": "094112233", "seats": "2"})
    page = helper.html("/events/") + helper.html(f"/events/{trip_id}")
    # номер целиком и без пробелов: короткий кусок бывает и в случайном номере похода
    assert "Secret" not in page and "94112233" not in page.replace("\u00a0", "")
    assert "13 տեղ" in page, "число свободных мест видно"


def test_helper_changes_only_own_events(app, helper, make_helper, event):
    helper.post("/events/new", event)
    trip_id, other = added(app)[0]["id"], make_helper("Anna")
    for stranger, target in ((other, trip_id), (helper, "sis")):
        assert stranger.get(f"/events/{target}").status_code == 404
        assert stranger.get(f"/events/new?from={target}").status_code == 404
        assert stranger.post(f"/events/{target}", event | {"title": "Hacked"}).status_code == 404
        assert stranger.post(f"/events/{target}/delete").status_code == 404
    assert added(app)[0]["name_hy"] == "Արագած"


def test_edit_keeps_what_the_club_added(app, club, helper, event):
    helper.post("/events/new", event)
    trip_id = added(app)[0]["id"]
    full = event | {"name_hy": "Արագած", "name_ru": "Арагац", "height": "4090", "held": "3"}
    club.post(f"/admin/trips/{trip_id}", full)
    helper.post(f"/events/{trip_id}", event | {"price": "9000"})
    [trip] = added(app)
    assert (trip["price"], trip["name_ru"], trip["height"], trip["held"]) == (9000, "Арагац", 4090, 3)
    assert trip["author"] == "Karen", "правка клуба не забирает ивент у помощника"


@pytest.mark.parametrize(
    "bad", [{"title": ""}, {"date_from": ""}, {"date_from": "2020-01-01"}, {"date_to": "2020-01-01"}]
)
def test_bad_event_is_not_saved(app, helper, event, bad):
    assert helper.post("/events/new", event | bad).status_code == 422
    assert added(app) == []


def test_repeat_moves_the_event_a_week_ahead(app, helper, event):
    helper.post("/events/new", event)
    page = helper.html(f"/events/new?from={added(app)[0]['id']}")
    next_week = (store.today() + timedelta(days=16)).isoformat()
    assert f'value="{next_week}"' in page and 'value="Արագած"' in page
    assert len(added(app)) == 1, "копия появится только после сохранения"


def test_event_with_requests_cannot_be_deleted(app, helper, visitor, event):
    helper.post("/events/new", event)
    trip_id = added(app)[0]["id"]
    visitor.post("/book", {"trip": trip_id, "name": "Ani", "phone": "094112233", "seats": "1"})
    helper.post(f"/events/{trip_id}/delete")
    assert len(added(app)) == 1


def test_photo_of_an_event_is_deleted_with_it(app, helper, event):
    """Раньше файл оставался на диске и открывался по прямой ссылке."""
    files = app.config["UPLOADS"]
    helper.post("/events/new", event | {"image": picture()}, content_type="multipart/form-data")
    [trip], [first] = added(app), photos(app)
    helper.post(f"/events/new?from={trip['id']}", event)
    helper.post(f"/events/{trip['id']}", event | {"image": picture()}, content_type="multipart/form-data")
    assert first.exists() and len(photos(app)) == 2, "прежнее фото ещё нужно повтору ивента"
    for trip in added(app):
        helper.post(f"/events/{trip['id']}/delete")
    assert [*files.iterdir()] == []


def test_closed_access_stops_working_at_once(app, club, helper, event):
    helper.post("/events/new", event)
    club.post("/admin/helpers/1", {"action": "close"})
    assert helper.get("/events/").location == "/events/login"
    assert len(added(app)) == 1, "ивенты остаются"


def test_new_code_replaces_the_old_one(club, helper):
    club.post("/admin/helpers/1", {"action": "code"})
    assert helper.get("/events/").status_code == 302


def test_code_is_not_stored(app, helper):
    data = b"".join(file.read_bytes() for file in app.config["DATA_DIR"].glob("aktivup.db*"))
    assert helper.code.encode() not in data and store.clean_code(helper.code).encode() not in data


def test_old_database_is_upgraded(tmp_path):
    """База прошлой версии: в походах ещё нет колонки author_id."""
    fill(create_app({"TESTING": True, "DATA_DIR": tmp_path}))
    conn = sqlite3.connect(tmp_path / "aktivup.db")
    conn.executescript(
        "ALTER TABLE trips DROP COLUMN author_id; DROP TABLE helpers; DROP TABLE schema_version;"
        "UPDATE trips SET price = 777;"
    )
    conn.close()
    app = create_app({"TESTING": True, "DATA_DIR": tmp_path})
    with app.app_context():
        assert store.trip("sis")["price"] == 777 and store.trip("sis")["author"] is None


@pytest.mark.parametrize("day", ["9999-12-31", "2027-W27-3", "20270701"])
def test_strange_dates_are_refused(app, helper, event, day):
    """От даты зависит, когда сотрутся телефоны, а сравнивает её база как текст."""
    assert helper.post("/events/new", event | {"date_from": day}).status_code == 422
    assert added(app) == []


def test_past_event_with_requests_is_not_moved(app, helper, visitor, event, monkeypatch):
    helper.post("/events/new", event)
    [before] = added(app)
    visitor.post("/book", {"trip": before["id"], "name": "Ani", "phone": "094112233", "seats": "1"})
    later = store.today() + timedelta(days=30)
    monkeypatch.setattr(store, "today", lambda: later)
    page = helper.post(f"/events/{before['id']}", event | {"date_from": later.isoformat()})
    assert i18n.texts("hy")["ev"]["over"] in page.get_data(as_text=True)
    assert added(app)[0]["date_from"] == before["date_from"]
    page = helper.html("/events/")
    assert f'href="/events/{before["id"]}"' not in page and f"/events/new?from={before['id']}" in page


def test_names_deleted_by_an_old_version_leave_the_file(tmp_path):
    """Прошлые версии удаляли заявки без secure_delete: имя оставалось в файле."""
    create_app({"TESTING": True, "DATA_DIR": tmp_path})
    file = tmp_path / "aktivup.db"
    conn = sqlite3.connect(file)
    conn.executescript(f"""
        {BEFORE_0_19} PRAGMA secure_delete = OFF; DROP TABLE schema_version;
        INSERT INTO bookings (code, token, trip_id, name, phone, seats, status)
        VALUES ('AU-1', 't', 'sis', 'Old Name', '094112233', 1, 'new');
        DELETE FROM bookings;""")
    conn.close()
    assert b"Old Name" in file.read_bytes()
    create_app({"TESTING": True, "DATA_DIR": tmp_path})
    assert b"Old Name" not in file.read_bytes()


def test_club_sees_when_a_helper_was_here(club, make_helper):
    a = i18n.texts("hy")["adm"]
    page = club.post("/admin/helpers", {"name": "Gor"}).get_data(as_text=True)
    assert a["h_never"] in page
    today = i18n.full_date(store.today().isoformat(), "hy")
    assert a["h_seen"].format(day=today) not in page
    make_helper("Lilit")
    page = club.html("/admin/helpers")
    assert page.count(a["h_seen"].format(day=today)) == page.count(a["h_never"]) == 1


def test_old_helper_is_not_called_a_stranger(app, club, helper, event):
    """До 0.20.0 день входа не записывался."""
    helper.post("/events/new", event)
    with app.app_context():
        db.get().execute("UPDATE helpers SET last_login = NULL")
    assert i18n.texts("hy")["adm"]["h_never"] not in club.html("/admin/helpers")
