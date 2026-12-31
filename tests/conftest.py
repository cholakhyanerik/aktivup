import io
import re
from contextvars import Context
from datetime import timedelta
from threading import Thread

import pytest
import waitress
from PIL import Image
from werkzeug.security import generate_password_hash

from aktivup import cli, create_app, db, forms, store

PASSWORD = "gagat-na-meste"
PASSWORD_HASH = generate_password_hash(PASSWORD)  # один на все тесты: scrypt нарочно медленный
# SQL, который возвращает базе вид версии 0.18: секреты личных ссылок лежали в ней как есть
BEFORE_0_19 = """ALTER TABLE bookings RENAME COLUMN token_hash TO token;
                 UPDATE schema_version SET version = 5;"""
TRIPS = {  # страна, вид, высота вершины и то, чем поход отличается от остальных
    "weekly": ("am", "day", None, {"date_from": None, "date_to": None}),
    "annapurna": ("np", "trek", 4130, {}),
    "elbrus": ("ru", "climb", 5642, {"capacity": 5, "price": 10000}),
    "kazbek": ("ge", "climb", 5054, {"capacity": 4, "held": 4}),
    "sis": ("tr", "climb", 3896, {}),
}


def picture(size=(3000, 2000)):
    file = io.BytesIO()
    Image.new("RGB", size, "#cbf222").save(file, "PNG")
    file.seek(0)
    return file, "photo.png"


def photos(app):
    """Загруженные фото. Рядом с каждым большим лежит копия для телефона, её здесь нет."""
    return [file for file in app.config["UPLOADS"].iterdir() if not file.stem.endswith("-s")]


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
        page = self.get("/events/login").get_data(as_text=True)  # форма есть и на пустом сайте
        key = re.search(r'name="csrf" value="([^"]+)"', page)[1]
        return self.http.post(url, data={"csrf": key, **(data or {})}, follow_redirects=follow, **kwargs)

    def login(self, password=PASSWORD):
        return self.post("/admin/login", {"password": password})


def fill(app):
    """Новый сайт пустой, поэтому походы и фото для тестов добавляем сами. Даты всегда в будущем."""
    with app.app_context():
        for shift, (name, (country, kind, height, more)) in enumerate(TRIPS.items()):
            start = store.today() + timedelta(days=30 + shift)
            values = {
                "id": name,
                "name_hy": name.title(),
                "country": country,
                "kind": kind,
                "date_from": start.isoformat(),
                "date_to": (start + timedelta(days=2)).isoformat(),
                "capacity": 12,
                "image": forms.KINDS[kind],
                "height": height,
                "peak": bool(height),
            }
            db.insert(db.get(), "trips", values | more)
        store.add_photo("img/share.png")
        store.add_photo("img/icon.svg")
    return app


@pytest.fixture
def empty_app(tmp_path):
    """Сайт сразу после запуска: клуб ещё ничего не добавил, есть только пароль."""
    app = create_app({"TESTING": True, "DATA_DIR": tmp_path})
    with app.app_context():
        store.set_setting("password", PASSWORD_HASH)
    return app


@pytest.fixture
def app(empty_app):
    return fill(empty_app)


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
def meanwhile(monkeypatch):
    """Выполняет другой запрос, пока сайт разбирает новость или рассказ о клубе: запись он уже прочитал."""

    def plan(request, *args, **kwargs):
        real = forms.with_photo

        def slow(*form):
            monkeypatch.setattr(forms, "with_photo", real)
            Context().run(request, *args, **kwargs)
            return real(*form)

        monkeypatch.setattr(forms, "with_photo", slow)

    return plan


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
