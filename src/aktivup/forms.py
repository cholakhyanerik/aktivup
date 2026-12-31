"""Разбор форм похода и новости. Их используют и управление клуба, и страница помощников."""

import re
from datetime import date, timedelta

from flask import g, request

from . import i18n, images, store

KINDS = {"day": "img/trip-weekly.svg", "trek": "img/trip-annapurna.svg", "climb": "img/trip-kackar.svg"}
FARTHEST = timedelta(days=3 * 366)
MARKS = "-–—•*"
MARK = re.compile(rf"[{MARKS}]+\s+")  # с пробелом: у «-10 °C» минус остаётся


def text(field: str, limit: int) -> str:
    # браузер считает перенос строки за один знак, а присылает два: без замены обрезался бы конец текста
    return request.form.get(field, "").replace("\r\n", "\n").strip()[:limit]


def things(field: str) -> str:
    """Список вещей, по одной в строке. Его вставляют из чата: убираем пустые строки и значки в начале."""
    rows = (MARK.sub("", row.strip()) for row in text(field, 1000).splitlines())
    return "\n".join(row for row in rows if row.strip(MARKS))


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
        "pack": things("pack"),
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


def sent_photo():
    file = request.files.get("image")
    return file if file and file.filename else None


def photo(old: str) -> str:
    """Новая картинка из формы, иначе прежняя."""
    return images.save(file) if (file := sent_photo()) else old


def picture(old: str, kind: str) -> str:
    """У похода картинка есть всегда: без своей берём рисунок по его типу."""
    return photo(old) or KINDS[kind]


def story(old: dict) -> tuple[dict, dict]:
    """Рассказ о клубе из формы и ошибки по полям.

    На всех языках должно быть написано одно и то же. Сайт не переводит, поэтому следит за двумя вещами:
    поле заполнено везде, а если его изменили на одном языке, то изменили и на остальных.
    """
    limits, t = {"title": 60, "lead": 600, "text": 1000}, g.t["story"]
    needed = {"title": g.t["nw"]["need_title"], "lead": g.t["nw"]["need_text"]}
    values, errors = {}, {}
    for field, limit in limits.items():
        new = {(name := f"{field}_{lang}"): text(name, limit) for lang in i18n.LANGS}
        empty = [name for name in new if not new[name]]
        same = [name for name in new if new[name] and new[name] == old[name]]
        # вписать недостающий текст или убрать лишний: это не новый рассказ, остальные языки он не меняет
        rewritten = any(new[name] and old[name] and new[name] != old[name] for name in new)
        if field in needed or len(empty) < len(new):  # text можно убрать, но сразу везде
            errors |= dict.fromkeys(empty, needed.get(field, t["missing"]))
        if rewritten and "only_here" not in request.form:
            errors |= dict.fromkeys(same, t["stale"])
        values |= new
    return with_photo(values, errors, old["image"])


def news(old: dict) -> tuple[dict, dict]:
    """Новость из формы и ошибки по полям.

    Заголовок без текста нельзя: страница взяла бы текст на другом языке и смешала их.
    """
    values = {f"title_{lang}": text(f"title_{lang}", 120) for lang in i18n.LANGS}
    values |= {f"text_{lang}": text(f"text_{lang}", 10_000) for lang in i18n.LANGS}
    written = [lang for lang in i18n.LANGS if values[f"title_{lang}"] or values[f"text_{lang}"]]
    errors = {
        f"{field}_{lang}": g.t["nw"][f"need_{field}"]
        for lang in written or [g.lang]
        for field in ("title", "text")
        if not values[f"{field}_{lang}"]
    }
    return with_photo(values, errors, old["image"])


def with_photo(values: dict, errors: dict, old: str) -> tuple[dict, dict]:
    """Добавляет к полям формы фото: новое, прежнее или никакого. С ошибкой в тексте новое не берём."""
    values["image"] = old
    if errors:
        if sent_photo():  # выбранный файл браузер не вернёт в форму
            errors["image"] = g.t["nw"]["again"]
        return values, errors
    try:
        values["image"] = photo("" if "no_image" in request.form else old)
    except images.BadImage:
        errors["image"] = g.t["adm"]["badimage"]
    return values, errors
