"""Кто получил копию базы или прочитал cookie, не откроет чужую заявку и не войдёт за помощника."""

import random
from contextlib import closing

from conftest import BEFORE_0_19, Browser

from aktivup import create_app, db, i18n, store

ANI = {"trip": "elbrus", "name": "Ani", "phone": "094112233", "seats": "1"}


def cookie(browser):
    """Что лежит в cookie. Прочитать её может любой, подпись мешает только изменить."""
    app = browser.http.application
    value = browser.http.get_cookie("session").value
    return str(app.session_interface.get_signing_serializer(app).loads(value))


def database(app):
    return b"".join(file.read_bytes() for file in app.config["DATA_DIR"].glob("aktivup.db*"))


def test_database_and_cookie_do_not_open_a_request(app, visitor, rows):
    link = visitor.post("/book", ANI).request.path
    token = link.removeprefix("/request/")
    assert len(token) == 24 and visitor.get(link).status_code == 200
    assert token.encode() not in database(app) and token not in cookie(visitor)
    [item] = rows()
    for known in item["code"], item["token_hash"], item["id"]:
        assert visitor.get(f"/request/{known}").status_code == 404


def test_browser_shows_only_its_own_requests(app, club, visitor):
    links = [visitor.post("/book", ANI | {"trip": trip}).request.path for trip in ("elbrus", "sis")]
    assert all(f'href="{link}"' in visitor.html("/book") for link in links)
    stranger = Browser(app)
    assert "/request/" not in stranger.html("/book")
    club.post("/admin/bookings/2/delete")
    other = stranger.post("/book", ANI).request.path  # в базе у неё тот же номер, что был у удалённой
    page = visitor.html("/book")
    assert links[0] in page and links[1] not in page and other not in page


def test_cookie_of_a_helper_has_no_code(helper):
    code = store.clean_code(helper.code)
    assert helper.get("/events/").status_code == 200
    inside = cookie(helper)
    assert helper.code not in inside and code not in inside
    with helper.http.application.app_context():
        kept = store.helper(1)["code_hash"]
    assert kept[:8] not in inside and db.digest(code)[:8] not in inside


def test_cookie_of_the_previous_version_is_not_an_error(helper):
    """До 0.19.0 в ней лежали сам код и секреты ссылок. Помощник входит ещё раз, и их там больше нет."""
    code = store.clean_code(helper.code)
    with helper.http.session_transaction() as session:
        session["helper"], session["mine"] = code, ["old-secret"]
    assert i18n.texts("hy")["req_mine"] not in helper.html("/book")
    assert helper.get("/events/").location == "/events/login"
    helper.post("/events/login", {"code": helper.code})
    helper.post("/book", ANI)
    assert helper.get("/events/").status_code == 200
    assert code not in cookie(helper) and "old-secret" not in cookie(helper)


def people(conn, amount, seed, secret):
    """Заявки с разными именами и телефонами. Данные случайные, но при одном seed всегда те же."""
    chance = random.Random(seed)
    phones = [f"+3749{number:07}" for number in chance.sample(range(10**7), amount)]
    tokens = [f"{chance.getrandbits(96):024x}" for _ in phones]

    def add():
        for number, (phone, token) in enumerate(zip(phones, tokens, strict=True), 1):
            name = "N" * chance.randint(2, 80)
            item = {"code": f"AU-{number}", secret: token, "trip_id": "weekly", "name": name, "phone": phone}
            db.insert(conn, "bookings", item | {"seats": 1, "status": "new"})

    conn.atomic(add)
    return phones, tokens


def left(app, secrets):
    file = database(app)
    return [secret for secret in secrets if secret.encode() in file]


def test_old_links_and_codes_work_after_the_update(app, helper, rows):
    """В базе прошлой версии лежали сами секреты ссылок, а код помощника закрывал один SHA-256.

    С этими данными без compact() один секрет оставался в пустой части файла.
    """
    plain = db.digest(store.clean_code(helper.code))
    with closing(db.connect(app.config["DATABASE"])) as conn:
        conn.executescript(BEFORE_0_19)
        conn.execute("UPDATE helpers SET code_hash = ?", (plain,))
        _, tokens = people(conn, 300, 50, "token")
    assert left(app, [plain, *tokens]) == [plain, *tokens]
    for _ in range(2):  # второй запуск ничего не меняет
        again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"]})
    assert left(app, [plain, *tokens]) == []
    guest = Browser(again)
    assert all(guest.get(f"/request/{token}").status_code == 200 for token in tokens[::100])
    guest.post(f"/request/{tokens[0]}/cancel")
    assert [item["status"] for item in rows()[:2]] == ["off", "new"]
    guest.post("/events/login", {"code": helper.code})
    assert guest.get("/events/").status_code == 200


def test_deleted_request_leaves_the_file(app):
    """С этими данными без compact() в файле оставался телефон из удалённой заявки."""
    chance = random.Random(2239)
    gone = chance.sample(range(120), 30 * chance.choice((1, 2, 3)))
    with app.app_context():
        phones, _ = people(db.get(), 120, 2239, "token_hash")
        for number in gone:
            store.delete_booking(number + 1)
    assert left(app, phones) == [phone for number, phone in enumerate(phones) if number not in gone]


def test_links_open_after_a_change_of_the_key(app, visitor):
    link = visitor.post("/book", ANI).request.path
    again = create_app({"TESTING": True, "DATA_DIR": app.config["DATA_DIR"], "SECRET_KEY": "k" * 32})
    assert Browser(again).get(link).status_code == 200
