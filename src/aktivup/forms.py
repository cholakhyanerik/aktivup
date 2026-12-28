"""Разбор формы похода. Её используют и управление клуба, и страница помощников."""

from datetime import date, timedelta

from flask import request

from . import i18n, images, store

KINDS = {"day": "img/trip-weekly.svg", "trek": "img/trip-annapurna.svg", "climb": "img/trip-kackar.svg"}
FARTHEST = timedelta(days=3 * 366)


def text(field: str, limit: int) -> str:
    return request.form.get(field, "").strip()[:limit]


def number(field: str) -> int | None:
    """Целое число из формы. Пустое поле и мусор: None."""
    try:
        return min(max(0, int(request.form.get(field, ""))), 100_000_000)
    except ValueError:
        return None


def trip_basics() -> dict:
    """Поля, которые есть в обеих формах."""
    form = request.form
    start = form.get("date_from") or None
    return {
        "country": form["country"] if form.get("country") in i18n.COUNTRIES else "xx",
        "country_other": text("country_other", 40),
        "kind": form["kind"] if form.get("kind") in KINDS else "day",
        "date_from": start,
        "date_to": (form.get("date_to") or start) if start else None,
        "price": number("price"),
        "capacity": number("capacity"),
        "meet": text("meet", 160),
        "plan": text("plan", 4000),
    }


def good_dates(start: str | None, end: str | None) -> bool:
    """Только ГГГГ-ММ-ДД: база сравнивает даты как текст. От даты похода считается и срок хранения
    телефонов, поэтому слишком далёкую не берём."""
    if not start:
        return True
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        return False
    return first <= last <= store.today() + FARTHEST and [start, end] == [f"{first}", f"{last}"]


def picture(old: str, kind: str) -> str:
    """Новая картинка из формы, иначе прежняя, иначе рисунок по типу похода."""
    if (file := request.files.get("image")) and file.filename:
        return images.save(file)
    return old or KINDS[kind]
