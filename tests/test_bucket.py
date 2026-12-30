"""Фото в R2. Среды Cloudflare здесь нет: вместо Images работает Pillow, вместо R2 словарь."""

import asyncio
import io
import os

import pytest
from PIL import Image, ImageCms

from aktivup import db, i18n, images, store
from aktivup.bucket import Photos

PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
NEWS = {"title_hy": "Ձմեռ", "text_hy": "Բացում ենք եղանակը։"}


class Refused(Exception):
    """В Cloudflare здесь JsException."""


async def shrink(photo, side, quality):
    """Как Images: настройку профиля цвета сохраняет, подпись автора тоже."""
    try:
        picture = Image.open(io.BytesIO(photo))
    except OSError as error:
        raise Refused("9412: это не картинка") from error
    picture.thumbnail((side, side))
    notes = Image.Exif()
    notes[0x8298] = "secret"
    file = io.BytesIO()
    picture.save(file, "JPEG", quality=quality, exif=notes, comment=b"secret", icc_profile=PROFILE)
    return file.getvalue()


class Cloud:
    """R2 и то, что вокруг Flask делает worker/entry.py."""

    def __init__(self, app):
        self.app, self.files, self.broken, self.full = app, {}, False, False
        self.photos = app.config["PHOTOS"] = Photos(app, self, shrink, Refused)

    async def put(self, key, value, options):
        assert options == {"httpMetadata": {"contentType": "image/jpeg"}}
        if self.full and self.files:  # первый файл фото лёг, второй нет
            raise Refused("R2 не отвечает")
        self.files[key] = value

    async def delete(self, keys):
        if self.broken:
            raise Refused("R2 не отвечает")
        for key in keys:
            self.files.pop(key, None)

    def ask(self, browser, url, form, field="image", photo=None):
        names = [asyncio.run(self.photos.accept(photo))] if photo else []
        sent = {field: [(io.BytesIO(name.encode()), "photo") for name in names]}
        response = browser.post(url, form | sent, content_type="multipart/form-data")
        asyncio.run(self.photos.settle([*filter(None, names)]))
        return response

    def tidy(self, waited):
        """Ежедневная уборка. waited: сколько часов ждут файлы, про которые ещё не решено."""
        with self.app.app_context():
            db.get().execute(
                "UPDATE loose_files SET since = strftime('%Y-%m-%dT%H:%M:%SZ', 'now', ?)",
                (f"-{waited} hours",),
            )
        asyncio.run(self.photos.tidy())

    def waiting(self):
        with self.app.app_context():
            return db.get().execute("SELECT COUNT(*) FROM loose_files").fetchone()[0]


@pytest.fixture
def cloud(app):
    return Cloud(app)


def photo(size=(2400, 1800)):
    file = io.BytesIO()
    Image.new("RGB", size, "#cbf222").save(file, "PNG")
    return file.getvalue()


def test_photo_is_added_shown_and_deleted(cloud, club, visitor):
    cloud.ask(club, "/admin/photos", {}, "photos", photo())
    small, big = sorted(cloud.files, key=lambda name: not name.endswith("-s.jpg"))
    assert f'src="/{big}" width="1600" height="1200" srcset="/{small} 960w, /{big} 1600w"' in visitor.html(
        "/gallery"
    )
    assert [Image.open(io.BytesIO(cloud.files[name])).size for name in (small, big)] == [
        (960, 720),
        (1600, 1200),
    ]
    for data in cloud.files.values():
        assert b"secret" not in data
        assert Image.open(io.BytesIO(data)).info["icc_profile"] == PROFILE, (
            "без профиля цвета были бы другими"
        )
    cloud.ask(club, "/admin/photos/3", {"action": "delete"})
    assert cloud.files == {} and cloud.waiting() == 0


def test_heavy_photo_becomes_light(cloud, club):
    noise = Image.frombytes("RGB", (1600, 1200), os.urandom(1600 * 1200 * 3)).resize((800, 600))
    file = io.BytesIO()
    noise.resize((2400, 1800)).save(file, "PNG")
    cloud.ask(club, "/admin/photos", {}, "photos", file.getvalue())
    assert len(cloud.files) == 2 and max(map(len, cloud.files.values())) <= images.MAX_BYTES


def test_new_photo_replaces_the_old_one(cloud, club):
    cloud.ask(club, "/admin/news/new", NEWS, photo=photo())
    first = set(cloud.files)
    with cloud.app.app_context():
        [post] = store.all_news()
    cloud.ask(club, f"/admin/news/{post['id']}", NEWS)
    assert set(cloud.files) == first, "правка текста фото не трогает"
    cloud.ask(club, f"/admin/news/{post['id']}", NEWS, photo=photo())
    assert len(cloud.files) == 2 and not first & set(cloud.files)


def test_photo_from_a_wrong_form_is_not_kept(cloud, club):
    assert cloud.ask(club, "/admin/news/new", {"title_hy": "Ձմեռ"}, photo=photo()).status_code == 422
    assert cloud.files == {} and cloud.waiting() == 0


@pytest.mark.parametrize("data", [b"<svg/>", b"\xff\xd8\xff\xe0", b"GIF89a"])
def test_not_a_picture(cloud, club, data):
    page = cloud.ask(club, "/admin/photos", {}, "photos", data).get_data(as_text=True)
    assert i18n.texts("hy")["adm"]["badimage"] in page and cloud.files == {}


@pytest.mark.parametrize(
    "answer", [b"", b"\xff\xd8", b"\xff\xd8\xff\xe0\x00\x10JFIF", b"\xff\xd8" + b"\xff" * 40, b"RIFF"]
)
def test_strange_answer_of_images_is_not_published(cloud, club, monkeypatch, answer):
    async def broken(*_):
        return answer

    monkeypatch.setattr(cloud.photos, "_shrink", broken)
    page = cloud.ask(club, "/admin/photos", {}, "photos", photo()).get_data(as_text=True)
    assert i18n.texts("hy")["adm"]["badimage"] in page and cloud.files == {}


def test_name_inside_a_form_is_not_trusted(cloud, club):
    """Имя файла в форму кладёт только сайт: чужое фото нельзя назвать своим, а потом удалить."""
    cloud.ask(club, "/admin/photos", {}, "photos", photo())
    known = {"image": (io.BytesIO(min(cloud.files).encode()), "photo")}
    assert club.post("/admin/news/new", NEWS | known, content_type="multipart/form-data").status_code == 422


def test_photo_is_deleted_later_if_r2_did_not_answer(cloud, club, visitor):
    for _ in range(2):
        cloud.ask(club, "/admin/photos", {}, "photos", photo())
    cloud.broken = True
    assert cloud.ask(club, "/admin/photos/3", {"action": "delete"}).status_code == 200
    assert visitor.html("/gallery").count('src="/uploads/') == 1 and len(cloud.files) == 4
    cloud.tidy(waited=2)
    assert cloud.waiting() == 1, "R2 всё ещё не отвечает"
    cloud.broken = False
    cloud.tidy(waited=0)
    assert len(cloud.files) == 4, "свежие не трогаем: их форму сайт ещё может разбирать"
    cloud.tidy(waited=2)
    assert len(cloud.files) == 2 and cloud.waiting() == 0


def test_r2_fails_in_the_middle_of_a_photo(cloud, club):
    """Человек видит страницу, а не обрыв, и половина фото в хранилище не остаётся."""
    cloud.full = True
    assert cloud.ask(club, "/admin/news/new", NEWS, photo=photo()).status_code == 422
    assert len(cloud.files) == 1 and cloud.waiting() == 1
    cloud.tidy(waited=2)
    assert cloud.files == {} and cloud.waiting() == 0


def test_site_stopped_before_the_form_was_saved(cloud, club, visitor):
    asyncio.run(cloud.photos.accept(photo()))
    assert len(cloud.files) == 2 and cloud.waiting() == 1
    cloud.tidy(waited=2)
    assert cloud.files == {} and cloud.waiting() == 0
