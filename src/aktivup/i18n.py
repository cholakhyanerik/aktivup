"""Тексты на трёх языках, даты, числа и склонения."""

import json
from datetime import date
from functools import cache
from pathlib import Path

LANGS = ("hy", "ru", "en")  # первый язык основной
COUNTRIES = ("am", "ge", "tr", "ir", "np", "ru")
NBSP = "\u00a0"


@cache
def texts(lang: str) -> dict:
    return json.loads((Path(__file__).parent / "locales" / f"{lang}.json").read_text(encoding="utf-8"))


@cache
def changes() -> list[dict]:
    """Что изменилось на сайте, новое сверху. Языки лежат рядом, чтобы перевод строки не забыли."""
    return json.loads((Path(__file__).parent / "locales" / "changes.json").read_text(encoding="utf-8"))


def pick(lang: str | None) -> str:
    return lang if lang in LANGS else LANGS[0]


def plural(n: int, forms: list[str]) -> str:
    """Форма слова для числа: ['место', 'места', 'мест'], ['spot', 'spots'] или ['տեղ']."""
    if len(forms) == 3:
        if n % 10 == 1 and n % 100 != 11:
            return forms[0]
        return forms[1] if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else forms[2]
    return forms[0] if n == 1 else forms[-1]


def spots(n: int, lang: str) -> str:
    return f"{n}{NBSP}{plural(n, texts(lang)['spots_n'])}"


def left(trip: dict, lang: str) -> str:
    t = texts(lang)
    if trip["free"] is None:
        return t["spots_tbc"]
    if trip["full"]:
        return t["no_spots"]
    return t["left"].format(n=trip["free"], spots=plural(trip["free"], t["spots_n"]))


def span(trip: dict) -> tuple[date, date] | None:
    if not trip["date_from"]:
        return None
    start = date.fromisoformat(trip["date_from"])
    return start, date.fromisoformat(trip["date_to"]) if trip["date_to"] else start


def dates(trip: dict, lang: str) -> str:
    if not (days_ := span(trip)):
        return texts(lang)["every_week"]
    start, end = days_
    months = texts(lang)["mon"]
    if start == end:
        return f"{start.day} {months[start.month - 1]}"
    if (start.year, start.month) == (end.year, end.month):
        return f"{start.day}–{end.day} {months[start.month - 1]}"
    return f"{start.day} {months[start.month - 1]} – {end.day} {months[end.month - 1]}"


def years(*trips: dict) -> str:
    """2027, а у похода через Новый год 2027–2028. У нескольких походов первый и последний год."""
    found = sorted(day.year for trip in trips for day in span(trip) or ())
    return "–".join(map(str, dict.fromkeys(found[:1] + found[-1:])))


def full_date(day: str, lang: str) -> str:
    when = date.fromisoformat(day)
    return f"{when.day} {texts(lang)['mon'][when.month - 1]} {when.year}"


def days(trip: dict, lang: str) -> str:
    if not (days_ := span(trip)):
        return ""
    return day_count((days_[1] - days_[0]).days + 1, lang)


def day_count(n: int, lang: str) -> str:
    return f"{n}{NBSP}{plural(n, texts(lang)['days'])}"


def kept(trip: dict, n: int | None, lang: str) -> str:
    """Как долго хранятся имя и телефон. Срок идёт от похода, а если даты нет, от заявки."""
    t = texts(lang)
    if not n:
        return t["keep"]
    return t["keep_trip" if trip["date_from"] else "keep_weekly"].format(days=day_count(n, lang))


def written_in(row: dict, field: str, lang: str) -> str:
    """На каком языке покажем поле: на нужном, а если перевода нет, на любом, который есть."""
    return next((code for code in (lang, *LANGS) if row[f"{field}_{code}"]), lang)


def tr(row: dict, field: str, lang: str) -> str:
    return row[f"{field}_{written_in(row, field, lang)}"]


def country(trip: dict, lang: str) -> str:
    return texts(lang)["cty"].get(trip["country"]) or trip["country_other"]


def money(n: int) -> str:
    return f"{n:,}".replace(",", NBSP) + NBSP + "֏"


def digits(phone: str) -> str:
    """Номер для ссылки wa.me: только цифры, с кодом страны. 094 12 34 56 → 37494123456."""
    number = "".join(ch for ch in phone if ch in "0123456789")
    if number.startswith("00"):
        return number[2:]
    if number.startswith("0"):
        return "374" + number[1:]
    return "374" + number if len(number) == 8 else number


def phone(value: str) -> str:
    number = digits(value)
    if len(number) == 11 and number.startswith("374"):
        return NBSP.join(("+374", number[3:5], number[5:8], number[8:]))
    return "+" + number
