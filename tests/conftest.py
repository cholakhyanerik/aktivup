import io
import re
from datetime import timedelta
from threading import Thread

import pytest
import waitress
from PIL import Image
from werkzeug.security import generate_password_hash

from aktivup import cli, create_app, db, store

PASSWORD = "gagat-na-meste"
PASSWORD_HASH = generate_password_hash(PASSWORD)  # один на все тесты: scrypt нарочно медленный


def picture(size=(3000, 2000)):
    file = io.BytesIO()
    Image.new("RGB", size, "#cbf222").save(file, "PNG")
    file.seek(0)
    return file, "photo.png"


class Browser:
    """Клиент, который сам подставляет CSRF-ключ, как это делает форма на странице."""

    def __init__(self, app):
        self.http = app.test_client()

    def get(self, url, **kwargs):
        return self.http.get(url, **kwargs)

    def html(self, url):
        response = self.get(url)
        assert response.status_code == 200, (url, response.status_code)
        return response.get_data(as_text=True)

    def post(self, url, data=None, follow=True, **kwargs):
        page = self.get("/book").get_data(as_text=True)
        key = re.search(r'name="csrf" value="([^"]+)"', page)[1]
        return self.http.post(url, data={"csrf": key, **(data or {})}, follow_redirects=follow, **kwargs)

    def login(self, password=PASSWORD):
        return self.post("/admin/login", {"password": password})


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATA_DIR": tmp_path})
    soon = store.today() + timedelta(days=30)
    with app.app_context():
        # даты и места не зависят от seed.json, иначе тесты устареют вместе с походами
        for shift, trip in enumerate(store.trips()):
            if trip["date_from"]:
                start = soon + timedelta(days=shift)
                values = {"date_from": start.isoformat(), "date_to": (start + timedelta(days=2)).isoformat()}
                db.update(db.get(), "trips", trip["id"], values)
        db.update(db.get(), "trips", "elbrus", {"capacity": 5, "held": 0, "price": 10000})
        db.update(db.get(), "trips", "kazbek", {"capacity": 4, "held": 4})
        store.set_setting("password", PASSWORD_HASH)
    return app


@pytest.fixture
def visitor(app):
    return Browser(app)


@pytest.fixture
def club(app):
    browser = Browser(app)
    browser.login()
    return browser


@pytest.fixture
def make_helper(app, club):
    """Клуб создаёт помощника, помощник входит со своим кодом."""

    def make(name="Karen"):
        page = club.post("/admin/helpers", {"name": name}).get_data(as_text=True)
        code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", page)[0]
        browser = Browser(app)
        browser.code = code
        browser.post("/events/login", {"code": code.lower().replace("-", " ")})
        return browser

    return make


@pytest.fixture
def helper(make_helper):
    return make_helper()


@pytest.fixture
def rows(app):
    def read():
        with app.app_context():
            return store.bookings()

    return read


@pytest.fixture
def real_server(tmp_path, monkeypatch):
    """Запускает cli.main() на настоящем waitress и вызывает ask(server), пока он работает."""

    def run(ask):
        def serve(app, **options):
            server = waitress.create_server(app, **options | {"port": 0})
            thread = Thread(target=server.run, daemon=True)
            thread.start()
            try:
                ask(server)
            finally:
                server.trigger.pull_trigger(server.close)  # закрывает его же поток, иначе гонка на сокете
                thread.join(10)
            assert not thread.is_alive()

        monkeypatch.setattr(waitress, "serve", serve)
        monkeypatch.setenv("AKTIVUP_DATA", str(tmp_path))
        monkeypatch.setenv("AKTIVUP_HOST", "127.0.0.1")
        cli.main()

    return run
