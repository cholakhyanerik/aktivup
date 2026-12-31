"""Рисунок вершин: клуб отмечает поход, гора встаёт на место сама."""

import re
from datetime import timedelta

import pytest

from aktivup import i18n, peaks, store

LATER = store.today() + timedelta(days=60)  # позже походов из conftest.py
DAY = {"kind": "climb", "country": "am", "date_from": f"{LATER}", "date_to": f"{LATER}"}


def names(page):
    [picture] = re.findall(r'<div class="range".*?</section>', page, re.DOTALL) or [""]
    return re.findall(r"<b>([^<]+)</b>", picture)


def test_club_adds_and_removes_a_peak_by_itself(club, visitor):
    before = names(visitor.html("/hikes"))
    assert before == ["Annapurna", "Elbrus", "Kazbek", "Sis"], "без отметки или даты горы нет"
    club.post("/admin/trips/new", DAY | {"name_hy": "Արագած", "height": "4090", "peak": "1"})
    assert names(visitor.html("/hikes")) == [*before, "Արագած"], "горы стоят по датам"
    with club.http.application.app_context():
        trip = next(trip for trip in store.trips() if trip["name_hy"] == "Արագած")
    assert "checked>" + i18n.texts("hy")["adm"]["peak"] in club.html(f"/admin/trips/{trip['id']}")
    club.post(f"/admin/trips/{trip['id']}", DAY | {"name_hy": "Արագած", "height": "4090"})
    assert names(visitor.html("/hikes")) == before


def test_mountains_grow_by_dates_and_low_ones_stand_in_front(visitor):
    page = visitor.html("/hikes")
    [picture] = re.findall(r"<svg viewBox=.*?</svg>", page[page.index('class="range"') :], re.DOTALL)
    assert re.findall(r'<g class="n(\d)">', picture) == ["2", "3", "1", "4"], "Elbrus, Kazbek, Annapurna, Sis"
    assert re.findall(r'class="flag n(\d)"', picture) == ["1", "2", "3", "4"]
    assert re.findall(r'<data value="(\d+)">(\d+)</data>', page) == [
        (height, height) for height in ("4130", "5642", "5054", "3896")
    ], "без скрипта высота стоит сразу"


@pytest.mark.parametrize("missing", ["height", "date_from"])
def test_peak_needs_a_date_and_a_height(club, visitor, missing):
    form = DAY | {"name_hy": "Արագած", "height": "4090", "peak": "1"} | {missing: ""}
    answer = club.post("/admin/trips/new", form)
    assert answer.status_code == 422 and i18n.texts("hy")["adm"]["badpeak"] in answer.text
    assert re.findall(r'<input id="f-(\w+)"[^>]* autofocus', answer.text) == [missing], (
        "сразу видно, что заполнить"
    )
    assert "Արագած" not in visitor.html("/hikes")


def test_heading_names_the_years_of_the_trips(club, visitor):
    visitor.get("/lang/ru")
    first, last = store.today() + timedelta(days=31), store.today() + timedelta(days=800)
    trip = DAY | {"name_hy": "Ա", "height": "4090", "peak": "1", "date_from": f"{last}", "date_to": f"{last}"}
    club.post("/admin/trips/new", trip)
    assert f"Вершины {first.year}–{last.year}<" in visitor.html("/hikes")


@pytest.mark.parametrize("heights", [[4090], [8091, 1500], [5642] * 6, [3000, 5000, 100] * 5])
def test_every_mountain_and_label_is_inside_the_picture(heights):
    picture = peaks.draw([{"height": height} for height in heights])
    assert picture["width"] >= 180 * len(heights) and len(picture["labels"]) == len(heights)
    xs = [x for x, _ in picture["labels"]]
    assert xs == sorted(xs) and all(0 < x < 100 for x in xs)
    tops = [y for _, y in picture["labels"]]
    assert min(tops) == tops[heights.index(max(heights))] > 20, "над самой высокой есть место для подписи"
    assert max(tops) < 100
    line = [*map(int, re.findall(r"-?\d+", picture["skyline"]))]
    assert line[::2] == sorted(line[::2]) and min(line[1::2]) == peaks.TOP
