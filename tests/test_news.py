import io
import re
import sqlite3
import time
from contextvars import Context

import pytest
from conftest import fill, photos, picture

from aktivup import create_app, forms, i18n, images, store

POST = {"title_hy": "Ձմեռային սեզոն", "text_hy": "Բացում ենք ձմեռային սեզոնը։\r\nՄիացե՛ք։"}


def saved(app):
    with app.app_context():
        return store.all_news()


def add(browser, post, area="events"):
    return browser.post(f"/{area}/news/new", post, content_type="multipart/form-data")


def test_helper_publishes_news(app, helper, visitor):
    page = add(helper, POST | {"image": picture()}).get_data(as_text=True)
    assert i18n.texts("hy")["nw"]["added"] in page and "Ձմեռային սեզոն" in page
    [post] = saved(app)
    assert f'href="/news/{post["id"]}"' in visitor.html("/news")
    page = visitor.html(f"/news/{post['id']}")
    assert "Բացում ենք ձմեռային սեզոնը։\nՄիացե՛ք։" in page
    assert i18n.full_date(store.today().isoformat(), "hy") in page
    assert visitor.get(f"/{post['image']}").status_code == 200
    assert "Karen" not in page + visitor.html("/news"), "имя помощника видит только клуб"


def test_text_is_shown_in_the_language_of_the_visitor_if_it_is_there(app, helper, visitor):
    add(helper, POST | {"title_ru": "Зимний сезон", "text_ru": "Открываем зимний сезон."})
    url = f"/news/{saved(app)[0]['id']}"
    visitor.get("/lang/ru")
    assert "Открываем зимний сезон." in visitor.html(url) and "Ձմեռային" not in visitor.html(url)
    visitor.get("/lang/en")
    assert '<h1 lang="hy">Ձմեռային սեզոն</h1>' in visitor.html(url), "без перевода показываем то, что есть"


@pytest.mark.parametrize(
    "bad, empty",
    [
        ({"title_hy": ""}, ["title_hy"]),
        ({"text_hy": " "}, ["text_hy"]),
        ({"title_hy": "", "text_hy": ""}, ["title_hy", "text_hy"]),
        ({"title_ru": "Зима"}, ["text_ru"]),
    ],
)
def test_title_and_text_go_together(app, helper, bad, empty):
    response = add(helper, POST | bad | {"image": picture()})
    page = response.get_data(as_text=True)
    assert response.status_code == 422
    assert re.findall(r'aria-describedby="(?:h-\w+ )?e-(\w+)"', page) == [*empty, "image"], (
        "ошибка видна у своего поля"
    )
    assert i18n.texts("hy")["nw"]["again"] in page, "браузер забыл выбранное фото"
    typed = [value.replace("\r\n", "\n").strip() for value in (POST | bad).values()]
    assert all(value in page for value in typed), "набранное не пропадает"
    assert saved(app) == [] == [*app.config["UPLOADS"].iterdir()]


def test_links_work_and_tags_do_not(app, helper, visitor):
    add(helper, POST | {"text_hy": "<script>alert(1)</script> https://example.com/a?b=1&c=2"})
    page = visitor.html(f"/news/{saved(app)[0]['id']}")
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    [link] = re.findall(r'<a [^>]*href="https://example.com[^>]*>', page)
    assert 'rel="noopener"' in link


@pytest.mark.parametrize("text", ["{}։", "({})։", "«{}»", "Կայքը՝ {}՝ այստեղ", "{}. Հետո", "«{}», {}։"])
def test_link_next_to_punctuation_opens(app, helper, visitor, text):
    address = "https://example.com/book"
    add(helper, POST | {"text_hy": text.replace("{}", address)})
    page = visitor.html(f"/news/{saved(app)[0]['id']}")
    links = re.findall(r'href="(https://example[^"]*)"', page)
    assert links == [address] * text.count("{}")


@pytest.mark.parametrize("text", ["." * 9998 + "a.", ">" * 9999 + "a", "),." * 3333])
def test_strange_text_does_not_freeze_the_site(app, helper, visitor, text):
    """Поиск ссылок в Jinja тратил на такой текст секунды, и всё это время ждали все посетители."""
    add(helper, POST | {"text_hy": text})
    url = f"/news/{saved(app)[0]['id']}"
    visitor.html(url)  # первый показ ещё и собирает шаблон
    start = time.perf_counter()
    visitor.html(url)
    assert time.perf_counter() - start < 0.5


def test_long_text_is_not_cut_because_of_line_breaks(app, helper):
    """Браузер считает перенос за один знак, а присылает два."""
    text = "ա\n" * 4999 + "վե"
    add(helper, POST | {"text_hy": text.replace("\n", "\r\n")})
    assert saved(app)[0]["text_hy"] == text


def test_helper_changes_only_own_news(app, helper, make_helper, club):
    add(helper, POST)
    add(club, POST | {"title_hy": "Ակումբից"}, "admin")
    by_club, own = saved(app)
    for stranger, post in ((make_helper("Anna"), own), (helper, by_club)):
        url = f"/events/news/{post['id']}"
        assert stranger.get(url).status_code == 404
        assert stranger.post(url, POST | {"title_hy": "Hacked"}).status_code == 404
        assert stranger.post(f"{url}/delete").status_code == 404
    assert saved(app) == [by_club, own]


def test_news_forms_are_closed_without_a_code(app, visitor, helper):
    add(helper, POST)
    url = f"/events/news/{saved(app)[0]['id']}"
    for page in ("/events/news/new", url):
        assert visitor.get(page).location == "/events/login"
    for page in ("/events/news/new", url, f"{url}/delete", url.replace("events", "admin")):
        assert visitor.post(page, POST | {"title_hy": "Hacked"}, follow=False).status_code == 302
    assert [post["title_hy"] for post in saved(app)] == [POST["title_hy"]]


def test_club_edits_and_hides_news_of_a_helper(app, club, helper, visitor):
    add(helper, POST)
    post_id = saved(app)[0]["id"]
    club.post(f"/admin/news/{post_id}", POST | {"title_en": "Winter", "text_en": "It begins.", "hidden": "1"})
    assert visitor.get(f"/news/{post_id}").status_code == 404 and post_id not in visitor.html("/news")
    helper.post(f"/events/news/{post_id}", POST | {"title_en": "Winter!", "text_en": "It begins."})
    [post] = saved(app)
    assert (post["title_en"], post["hidden"], post["author"]) == ("Winter!", 1, "Karen")
    assert "Karen" in club.html("/admin/news")


def test_photo_leaves_the_disk_when_it_is_not_needed(app, helper):
    files = app.config["UPLOADS"]
    add(helper, POST | {"image": picture()})
    [first], url = photos(app), f"/events/news/{saved(app)[0]['id']}"
    helper.post(url, POST)
    assert first.exists(), "правка текста фото не трогает"
    helper.post(url, POST | {"image": picture()}, content_type="multipart/form-data")
    [second] = photos(app)
    assert second != first
    helper.post(url, POST | {"no_image": "1"})
    assert [*files.iterdir()] == [] and saved(app)[0]["image"] == ""
    helper.post(url, POST | {"image": picture()}, content_type="multipart/form-data")
    helper.post(f"{url}/delete")
    assert [*files.iterdir()] == [] == saved(app)


@pytest.fixture
def meanwhile(monkeypatch):
    """Выполняет другой запрос, пока сайт обрабатывает форму: сразу после того, как прочитал запись."""

    def plan(request, *args, **kwargs):
        real = forms.news

        def slow(old):
            monkeypatch.setattr(forms, "news", real)
            Context().run(request, *args, **kwargs)
            return real(old)

        monkeypatch.setattr(forms, "news", slow)

    return plan


def test_editing_the_text_keeps_a_photo_added_meanwhile(app, helper, club, meanwhile):
    add(helper, POST | {"image": picture()})
    post_id = saved(app)[0]["id"]
    new_photo = POST | {"image": picture()}
    meanwhile(club.post, f"/admin/news/{post_id}", new_photo, content_type="multipart/form-data")
    helper.post(f"/events/news/{post_id}", POST | {"title_hy": "Նոր վերնագիր"})
    [post], [file] = saved(app), photos(app)
    assert (post["title_hy"], post["image"]) == ("Նոր վերնագիր", f"uploads/{file.name}")


@pytest.mark.parametrize("deleted", [False, True])
def test_two_photos_at_once_leave_no_extra_files(app, helper, club, meanwhile, deleted):
    add(helper, POST | {"image": picture()})
    url = f"news/{saved(app)[0]['id']}"
    if deleted:
        meanwhile(club.post, f"/admin/{url}/delete")
    else:
        meanwhile(club.post, f"/admin/{url}", POST | {"image": picture()}, content_type="multipart/form-data")
    helper.post(f"/events/{url}", POST | {"image": picture()}, content_type="multipart/form-data")
    files = {f"uploads/{file.name}" for file in app.config["UPLOADS"].iterdir()}
    needed = [file for post in saved(app) for file in images.files(post["image"])]
    assert files == {*needed} and len(files) == (0 if deleted else 2)


def test_post_is_deleted_while_someone_looks_at_its_photo(app, helper):
    """Windows не даёт удалить открытый файл, и раньше помощник видел ошибку 500."""
    add(helper, POST | {"image": picture()})
    [photo] = photos(app)
    with photo.open("rb"):
        assert helper.post(f"/events/news/{saved(app)[0]['id']}/delete").status_code == 200
    assert saved(app) == []


def test_not_a_picture_is_refused(app, helper):
    assert add(helper, POST | {"image": (io.BytesIO(b"<svg/>"), "x.png")}).status_code == 422
    assert saved(app) == [] == [*app.config["UPLOADS"].iterdir()]


def test_news_is_split_into_pages_newest_first(app, visitor):
    with app.app_context():
        for number in range(store.NEWS_PAGE + 1):
            store.save_news(None, {"title_hy": f"N{number}.", "text_hy": "-"})
    first, second = visitor.html("/news"), visitor.html("/news?page=2")
    assert first.index(f"N{store.NEWS_PAGE}.") < first.index("N1.") and "N0." not in first
    assert "N0." in second and "N1." not in second
    assert 'href="/news?page=2"' in first and "page=3" not in second


@pytest.mark.parametrize("page", ["0", "-5", "x", "9" * 30])
def test_strange_page_numbers_do_not_break_the_site(visitor, page):
    assert visitor.get(f"/news?page={page}").status_code in (200, 404)
    assert visitor.get(f"/news/{page}").status_code == 404


def test_database_without_news_is_upgraded(tmp_path):
    fill(create_app({"TESTING": True, "DATA_DIR": tmp_path}))
    conn = sqlite3.connect(tmp_path / "aktivup.db")
    conn.executescript("DROP TABLE news; UPDATE trips SET price = 777;")
    conn.close()
    app = create_app({"TESTING": True, "DATA_DIR": tmp_path})
    assert saved(app) == []
    with app.app_context():
        assert store.trip("sis")["price"] == 777
