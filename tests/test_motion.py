"""Движение: только для тех, кто его не отключил, и страница никогда не ждёт скрипт."""

import re
from pathlib import Path

import pytest
from conftest import picture

import aktivup

SITE = Path(aktivup.__file__).parent
CSS = re.sub(r"/\*.*?\*/", "", (SITE / "static/css/site.css").read_text(encoding="utf-8"), flags=re.DOTALL)
JS = (SITE / "static/js/site.js").read_text(encoding="utf-8")
ALLOWED = re.compile(r"@media [^{,]*prefers-reduced-motion: no-preference\)[^{,]*{")  # запятая значит «или»
MOVES = re.compile(r"animation|transition|@keyframes|(?<!over)scroll-behavior|\.wait|\.go\b")


def without_motion(css: str) -> str:
    """Стили, которые получит человек с отключённым движением."""
    while found := ALLOWED.search(css):
        depth, end = 1, found.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        css = css[: found.start()] + css[end:]
    return css


def test_nothing_moves_for_those_who_asked_for_calm(visitor):
    assert MOVES.search(CSS) and not MOVES.search(without_motion(CSS))
    [rule] = re.findall(r"<style[^>]*>(.*@view-transition.*)</style>", visitor.html("/"))
    assert "@view-transition" not in without_motion(rule)


def test_script_moves_things_through_one_door():
    """Каждый вызов проверяет настройку человека, поэтому новый мимо проверки не пройдёт."""
    assert re.findall(r".*\.animate\(.*", JS) == [
        "  if (moves.matches) node.animate(frames, { easing: 'cubic-bezier(.16, 1, .3, 1)', ...options });"
    ]
    assert JS.count("startViewTransition(") == 1 and "!moves.matches || !passages" in JS
    assert JS.count("classList.add('wait')") == 1 and "if (moves.matches) {\n  const late" in JS
    assert "classList.add('wait');\n    seen.observe(node);" in JS, "спрятанное обязательно кто-то покажет"


def test_delay_without_a_number_does_not_cancel_the_rule():
    """Незаданная переменная в transition молча отменила бы его целиком."""
    assert "var(--n, 0)" in CSS and not re.findall(r"var\(--(?:n|beat)\)", CSS)


@pytest.mark.parametrize("url", ["/", "/hikes", "/news", "/trip/sis", "/gallery", "/book"])
def test_page_from_the_server_hides_nothing(visitor, url):
    assert not re.search(r'class="[^"]*\b(wait|go)\b', visitor.html(url))


def test_working_pages_open_at_once(club, helper, visitor):
    assert "@view-transition" in visitor.html("/") and "@view-transition" in club.html("/hikes")
    assert "@view-transition" not in club.html("/admin/") + club.html("/admin/trips") + helper.html(
        "/events/"
    )


def test_photo_of_a_post_has_one_name_everywhere(club, visitor):
    for text in ("Առաջին", "Երկրորդ"):
        post = {"title_hy": text, "text_hy": text, "image": picture()}
        club.post("/admin/news/new", post, content_type="multipart/form-data")
    club.post("/admin/news/new", {"title_hy": "Առանց նկարի", "text_hy": "Տեքստ"})
    names = re.compile(r"([^\n>}]+) img { view-transition-name: (post-\w+); }")
    cards = names.findall(visitor.html("/news"))
    assert [place.strip() for place, _ in cards] == [".news li:nth-child(2)", ".news li:nth-child(3)"]
    assert names.findall(visitor.html("/")) == cards
    for _, name in cards:
        page = visitor.html(f"/news/{name.removeprefix('post-')}")
        assert names.findall(page) == [(".post", name)]
