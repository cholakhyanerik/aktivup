import csv
import io
import re
from datetime import timedelta

import pytest
from conftest import photos, picture
from PIL import Image

from aktivup import db, i18n, images, store

ANI = {"trip": "elbrus", "name": "Ani", "phone": "094112233", "seats": "2"}
TRIP = {
    "name_hy": "Արագած",
    "kind": "climb",
    "country": "am",
    "capacity": "20",
    "price": "10000",
    "held": "0",
}


PAGES = """/admin/ /admin/trips /admin/trips/new /admin/trips/sis /admin/trips/sis/people /admin/news
    /admin/trips/sis/people/table /admin/news/new /admin/photos /admin/story"""


@pytest.mark.parametrize("url", [*PAGES.split(), "/admin/helpers", "/admin/settings"])
def test_club_section_is_closed(visitor, club, url):
    assert visitor.get(url).location == "/admin/login"
    assert club.get(url).status_code == 200


def test_wrong_password(visitor):
    visitor.login("wrong")
    assert visitor.get("/admin/").status_code == 302


def test_changing_the_password_ends_old_sessions(app, club):
    with app.app_context():
        store.set_setting("password", "scrypt:other")
    assert club.get("/admin/").status_code == 302


def test_queue_moves_when_a_seat_is_freed(app, visitor, club, rows):
    visitor.post("/book", ANI | {"seats": "5"})
    visitor.post("/book", ANI | {"name": "Gor", "seats": "1"})
    first, second = rows()
    assert (first["status"], second["status"]) == ("new", "wait")

    club.post(f"/admin/bookings/{second['id']}", {"status": "ok"})
    assert rows()[1]["status"] == "wait", "мест нет, из очереди не пускаем"

    club.post(f"/admin/bookings/{first['id']}", {"status": "off"})
    assert 'value="ok">' in club.html("/admin/")
    club.post(f"/admin/bookings/{second['id']}", {"status": "ok"})
    assert rows()[1]["status"] == "ok"


def test_old_page_of_the_club_does_not_undo_a_cancellation(club, visitor, rows):
    link = visitor.post("/book", ANI).request.path
    club.post("/admin/bookings/1", {"status": "ok", "was": "new", "row": "1"})
    page = club.html("/admin/")
    assert 'name="was" value="ok"' in page
    visitor.post(f"{link}/cancel")
    answer = club.post("/admin/bookings/1", {"status": "ok", "was": "ok", "row": "1", "paid": "1"})
    assert (rows()[0]["status"], rows()[0]["paid"]) == ("off", 0)
    assert i18n.texts("hy")["adm"]["changed"] in answer.text


def test_paid_mark(club, visitor, rows):
    visitor.post("/book", ANI)
    club.post("/admin/bookings/1", {"status": "ok", "paid": "1", "row": "1"})
    assert (rows()[0]["status"], rows()[0]["paid"]) == ("ok", 1)
    assert "20\u00a0000\u00a0֏" in club.html("/admin/")


def test_club_adds_a_request_by_hand(club, rows):
    club.post("/admin/bookings", ANI)
    assert rows()[0]["name"] == "Ani" and rows()[0]["channel"] == ""


def test_new_trip_with_picture_appears_on_the_site(app, club, visitor):
    start = store.today() + timedelta(days=5)
    data = TRIP | {"date_from": start.isoformat(), "date_to": start.isoformat(), "image": picture()}
    club.post("/admin/trips/new", data, content_type="multipart/form-data")
    page = visitor.html("/hikes")
    assert "Արագած" in page and "10\u00a0000\u00a0֏" in page
    [file] = photos(app)
    assert max(Image.open(file).size) == 1600
    response = visitor.get(f"/uploads/{file.name}")
    assert response.status_code == 200
    assert response.cache_control.s_maxage == 3600, "удалённое фото исчезает из Cloudflare за час"


def test_trip_with_wrong_dates_is_refused(club):
    data = TRIP | {"date_from": "2027-05-10", "date_to": "2027-05-01"}
    assert club.post("/admin/trips/new", data).status_code == 422


def test_only_the_armenian_name_is_required(club):
    """required="False" для браузера тоже «обязательно», и форма не отправлялась бы без перевода."""
    assert re.findall(r'name="(\w+)"[^>]* required', club.html("/admin/trips/new")) == ["name_hy"]


def test_hidden_trip_disappears(club, visitor):
    club.post("/admin/trips/sis", TRIP | {"name_hy": "Սիս", "hidden": "1"})
    assert visitor.get("/trip/sis").status_code == 404


def test_trip_with_requests_cannot_be_deleted(club, visitor):
    visitor.post("/book", ANI)
    club.post("/admin/trips/elbrus/delete")
    club.post("/admin/trips/sis/delete")
    assert visitor.get("/trip/elbrus").status_code == 200
    assert visitor.get("/trip/sis").status_code == 404


def test_picture_of_a_deleted_trip_leaves_the_disk(app, club):
    for _ in range(2):  # второе фото заменяет первое
        club.post("/admin/trips/sis", TRIP | {"image": picture()}, content_type="multipart/form-data")
        assert len([*app.config["UPLOADS"].iterdir()]) == 2, "фото и его копия для телефона"
    club.post("/admin/trips/sis/delete")
    assert [*app.config["UPLOADS"].iterdir()] == []


def test_photos(app, club, visitor):
    club.post("/admin/photos", {"photos": [picture(), picture()]}, content_type="multipart/form-data")
    assert visitor.html("/gallery").count('<img src="/uploads/') == 2
    club.post("/admin/photos/3", {"action": "first", "caption_hy": "Նոր"})
    assert 'class="big">\n      <img src="/uploads/' in visitor.html("/gallery")
    club.post("/admin/photos/3", {"action": "delete"})
    assert len(photos(app)) == 1 and len([*app.config["UPLOADS"].iterdir()]) == 2


def test_club_chooses_the_two_photos_of_the_home_page(club, visitor):
    club.post("/admin/photos", {"photos": [picture(), picture()]}, content_type="multipart/form-data")

    def order():
        return re.findall(r'action="/admin/photos/(\d+)"', club.html("/admin/photos"))

    assert order() == ["1", "2", "3", "4"]
    club.post("/admin/photos/4", {"action": "second"})
    assert order() == ["1", "4", "2", "3"]
    for number in "4", "1", "99":  # уже второе, первое и чужое: порядок тот же
        club.post(f"/admin/photos/{number}", {"action": "second"})
        assert order() == ["1", "4", "2", "3"]
    page = club.html("/admin/photos")
    a = i18n.texts("hy")["adm"]
    assert page.count(a["place1"]) == page.count(a["place2"]) == 1
    assert page.count('value="second"') == 2 and page.count('value="first"') == 3


def test_too_many_photos_at_once(app, club):
    many = {"photos": [picture((8, 8)) for _ in range(images.MAX_PHOTOS + 1)]}
    assert club.post("/admin/photos", many, content_type="multipart/form-data").status_code == 413
    assert photos(app) == []


def test_limits_stand_next_to_every_field_for_photos(club, helper):
    a = i18n.texts("hy")["adm"]
    page = club.html("/admin/photos")
    assert a["limit_many"].format(n=30) in page and a["limit_mb"].format(mb=40) in page
    pages = club.html("/admin/trips/new"), club.html("/admin/news/new"), helper.html("/events/new")
    assert all(a["limit_mb"].format(mb=20) in page for page in pages)


def test_phone_gets_a_small_copy(app, club, visitor):
    club.post("/admin/photos", {"photos": picture((2000, 3000))}, content_type="multipart/form-data")
    tag = re.search(r'<img src="/uploads/[^>]+>', visitor.html("/gallery"))[0]
    offered = dict(re.findall(r"(/uploads/[^ ]+) (\d+)w", tag))
    assert [*offered.values()] == ["640", "1067"] and 'width="1067" height="1600"' in tag
    for url, width in offered.items():
        size = Image.open(io.BytesIO(visitor.get(url).data)).size
        assert abs(size[0] - int(width)) <= 1 and max(size) in (960, 1600)


def test_photo_of_an_old_version_still_works(app, club, visitor):
    """У фото до 0.18.0 в имени нет размера, и копии для телефона тоже нет."""
    name = "0123456789abcdef01234567.jpg"
    (app.config["UPLOADS"] / name).write_bytes(b"old")
    with app.app_context():
        store.add_photo(f"uploads/{name}")
    page = visitor.html("/gallery")
    assert f'src="/uploads/{name}"' in page and "srcset" not in page
    club.post("/admin/photos/3", {"action": "delete"})
    assert [*app.config["UPLOADS"].iterdir()] == []


def test_hidden_notes_inside_a_photo_are_not_published(app, club):
    file, exif = io.BytesIO(), Image.Exif()
    exif[0x010E] = "secret place"
    Image.new("RGB", (40, 30)).save(file, "JPEG", comment=b"secret name", exif=exif)
    assert file.getvalue().count(b"secret") == 2
    file.seek(0)
    club.post("/admin/photos", {"photos": (file, "a.jpg")}, content_type="multipart/form-data")
    [photo] = app.config["UPLOADS"].iterdir()
    assert b"secret" not in photo.read_bytes()


def test_gallery_offers_to_enlarge_only_if_it_can(club, visitor):
    hint = i18n.texts("hy")["gP"]
    assert hint in visitor.html("/gallery")
    club.post("/admin/photos/1", {"action": "delete"})
    assert hint not in visitor.html("/gallery")


def test_not_a_picture(app, club):
    club.post(
        "/admin/photos",
        {"photos": (io.BytesIO(b"<svg onload=alert(1)>"), "x.png")},
        content_type="multipart/form-data",
    )
    assert list(app.config["UPLOADS"].iterdir()) == []


@pytest.mark.parametrize("name", ["new_club", "@new_club", "https://www.instagram.com/new_club/?hl=ru"])
def test_settings(club, visitor, name):
    club.post("/admin/settings", {"whatsapp": "055 123456", "instagram": name, "payment": "Idram 1"})
    page = visitor.html("/")
    assert "https://wa.me/37455123456" in page and "https://ig.me/m/new_club" in page


# ---------- список участников ----------
def table(club):
    """Таблица так, как её прочитает Excel."""
    response = club.get("/admin/trips/elbrus/people/table")
    assert response.mimetype == "text/csv" and response.cache_control.no_store
    text = response.data.decode("utf-8-sig")
    return [*csv.reader(io.StringIO(text), delimiter=";")]


def test_list_has_those_who_hold_a_seat(club, visitor):
    visitor.post("/book", ANI | {"first": "1"})
    club.post("/admin/bookings/1", {"status": "ok", "paid": "1", "row": "1"})
    for name, seats in ("Gor", "2"), ("Lilit", "1"), ("Aram", "1"):
        visitor.post("/book", ANI | {"name": name, "seats": seats})
    club.post("/admin/bookings/3", {"status": "off"})  # Aram остаётся в очереди
    page = club.html("/admin/trips/elbrus/people")
    assert re.findall(r'<th scope="row"[^>]*>(\w+)', page) == ["Ani", "Gor"]
    owes = i18n.texts("hy")["adm"]["owes"].format(sum="20\u00a0000\u00a0֏")
    assert 'href="tel:+37494112233"' in page and page.count(owes) == 1, "Ani уже оплатила"
    head, *rows = table(club)
    assert [row[:3] for row in rows] == [["Ani", "+374 94 112 233", "2"], ["Gor", "+374 94 112 233", "2"]]
    yes, st = i18n.texts("hy")["msg_yes"], i18n.texts("hy")["st"]
    assert [row[3:6] for row in rows] == [[yes, st["ok"], yes], ["", st["new"], ""]] and len(head) == 7
    assert 'href="/admin/trips/elbrus/people"' in club.html("/admin/")


def test_name_does_not_become_a_formula(club, visitor):
    for name in '=HYPERLINK("http://evil")', "+1+1", "-1+1", "@SUM(1)", "Ani; =1+1":
        visitor.post("/book", ANI | {"trip": "sis", "name": name, "seats": "1"})
    response = club.get("/admin/trips/sis/people/table")
    names = [row[0] for row in csv.reader(io.StringIO(response.data.decode("utf-8-sig")), delimiter=";")][1:]
    assert names == ['\'=HYPERLINK("http://evil")', "'+1+1", "'-1+1", "'@SUM(1)", "Ani; =1+1"]


@pytest.mark.parametrize("lang, foreign", [("ru", ","), ("en", ";")])
def test_excel_of_another_country_finds_no_formula(club, visitor, lang, foreign):
    """Разделитель в Excel зависит от страны, а не от языка сайта."""
    visitor.post("/book", ANI | {"name": f"Ani{foreign}=WEBSERVICE(B3){foreign}x"})
    club.get(f"/lang/{lang}")
    text = club.get("/admin/trips/elbrus/people/table").data.decode("utf-8-sig")
    cells = [cell for row in csv.reader(io.StringIO(text), delimiter=foreign) for cell in row]
    assert "WEBSERVICE" in text and not any(cell.startswith(("=", "+", "-", "@")) for cell in cells)


def test_english_table_has_commas(club, visitor):
    visitor.post("/book", ANI)
    club.get("/lang/en")
    assert '"Name","Phone","Spots"' in club.get("/admin/trips/elbrus/people/table").text


def test_erased_people_are_not_on_the_list(app, club, visitor):
    visitor.post("/book", ANI)
    with app.app_context():
        db.get().execute("UPDATE bookings SET name = '', phone = ''")
    page = club.html("/admin/trips/elbrus/people")
    assert i18n.texts("hy")["adm"]["people_none"] in page and "<table" not in page


def test_list_of_an_unknown_trip(club):
    assert club.get("/admin/trips/none/people").status_code == 404
    assert club.get("/admin/trips/none/people/table").status_code == 404
