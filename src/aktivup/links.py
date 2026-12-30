"""Ссылки на чаты и календари, тексты сообщений и писем, таблица участников."""

import csv
import io
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import quote, urlencode

from flask import url_for
from jinja2.utils import urlize
from markupsafe import Markup

from . import i18n, images


def image(file: str) -> str:
    """Путь из базы → адрес: uploads/… загрузил клуб, остальное лежит в static."""
    if file.startswith("uploads/"):
        return url_for("public.upload", name=file.removeprefix("uploads/"))
    return url_for("static", filename=file or "img/trip-weekly.svg")


def photo(file: str, sizes: str) -> Markup:
    """Адрес фото для <img>. sizes: сколько места оно занимает, по нему телефон выбирает маленькую копию."""
    found = Markup('src="{}"').format(image(file))
    if size := images.size(file):  # браузер заранее оставит место, и текст под фото не прыгнет
        found += Markup(' width="{}" height="{}"').format(*size)
    if len(widths := images.copies(file)) > 1:
        every = ", ".join(f"{image(path)} {width}w" for path, width in widths.items())
        found += Markup(' srcset="{}" sizes="{}"').format(every, sizes)
    return found


def preview(file: str) -> str:
    """Картинка для ссылки, которую прислали в чат. Рисунки SVG чаты не показывают, вместо них логотип."""
    if file.startswith("uploads/"):
        return url_for("public.upload", name=file.removeprefix("uploads/"), _external=True)
    return url_for("static", filename="img/share.png", _external=True)


LONG_RUN = re.compile(r"([.,)>]{20})[.,)>]+")
ARMENIAN = re.compile("([«»։՝])")  # эти знаки urlize считает частью адреса, и ссылка не открывается


def linked(text: str) -> Markup:
    """Текст, в котором адреса можно нажать. Всё остальное urlize экранирует.

    Время urlize растёт как квадрат длины ряда из точек, запятых и скобок: десять тысяч точек
    останавливали весь сайт на секунды. Поэтому от такого ряда оставляем двадцать знаков.
    """
    parts = ARMENIAN.split(LONG_RUN.sub(r"\1", text))
    return Markup("".join(urlize(part, target="_blank", rel="noopener") for part in parts))


# ---------- чаты ----------
def whatsapp(phone: str, text: str = "") -> str:
    return f"https://wa.me/{i18n.digits(phone)}" + (f"?text={quote(text)}" if text else "")


def instagram(username: str) -> str:
    # Instagram не принимает готовый текст в ссылке, поэтому его копирует кнопка на странице
    return f"https://ig.me/m/{quote(username)}"


def _title(trip: dict, lang: str) -> str:
    return f"{i18n.tr(trip, 'name', lang)}, {i18n.dates(trip, lang)} {i18n.years(trip)}".strip()


def request_text(item: dict, trip: dict, lang: str) -> str:
    """Сообщение посетителя клубу: заявка или отмена."""
    t = i18n.texts(lang)
    off = item["status"] == "off"
    lines = [
        t["msg_bye"] if off else t["msg_hello"],
        f"{t['msg_trip']}: {_title(trip, lang)}",
        None if off else f"{t['qty']}: {item['seats']}",
        f"{t['name']}: {item['name']}",
        None if off else f"{t['tel']}: {item['phone']}",
        f"{t['first']}: {t['msg_yes']}" if item["first_time"] and not off else None,
        t["st"]["wait"] if item["status"] == "wait" else None,
        f"{t['msg_code']}: {item['code']}",
    ]
    return "\n".join(line for line in lines if line)


def reply_text(item: dict, trip: dict, payment: str, position: int, lang: str) -> str:
    """Ответ клуба посетителю, зависит от статуса заявки."""
    m = i18n.texts(lang)["adm"]
    pay = f" {payment}" if payment else m["m_pay"] if trip["price"] else ""
    return m[f"m_{item['status']}"].format(
        name=item["name"],
        trip=_title(trip, lang),
        n=item["seats"],
        pos=position,
        meet=m["m_meet"].format(v=trip["meet"]) if trip["meet"] else "",
        sum=m["m_sum"].format(v=i18n.money(trip["price"] * item["seats"])) if trip["price"] else "",
        pay=pay,
    )


# ---------- письма клубу ----------
def hello_letter(link: str, lang: str) -> tuple[str, str]:
    m = i18n.texts(lang)["mail"]
    return m["hello"], m["hello_text"].format(link=link)


def _one_line(text: str) -> str:
    """Название похода пишет и помощник: с новой строки он добавил бы в письмо что-то от имени сайта."""
    return " ".join("".join(ch if ch.isprintable() else " " for ch in text).split())


def letter(items: list[dict], link: str, lang: str) -> tuple[str, str]:
    """Тема и текст письма о заявках. Имён и телефонов здесь быть не должно, см. letters.py."""
    m = i18n.texts(lang)["mail"]
    rows = [
        m["row"].format(
            what=m[item["status"]],
            trip=_one_line(_title(item, lang)),
            n=item["seats"],
            code=item["code"],
            link=f"{link}#b{item['id']}",
        )
        for item in items
    ]
    subject = m["many"].format(n=len(items)) if len(items) > 1 else rows[0].splitlines()[0]
    return subject, "\n\n".join([*rows, m["end"]])


# ---------- таблица участников ----------
def _cell(text: str) -> str:
    """Имя пишет посетитель, а текст, который начинается с этих знаков, Excel выполнил бы как формулу."""
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def table(people: list[dict], lang: str) -> str:
    """CSV для Excel и Google Таблиц. Excel ждёт запятую только в английской версии, иначе точку с запятой.

    Ждёт он разделитель своей страны, а не языка сайта. Поэтому кавычки везде: без них чужой разделитель
    внутри имени начал бы новую ячейку, и в ней могла бы оказаться формула.
    """
    t, file = i18n.texts(lang), io.StringIO()
    a, yes = t["adm"], t["msg_yes"]
    rows = csv.writer(file, delimiter="," if lang == "en" else ";", quoting=csv.QUOTE_ALL)
    rows.writerow([a["name"], a["phone"], a["seats"], a["first"], t["status"], a["paid"], t["msg_code"]])
    rows.writerows(
        [
            _cell(item["name"]),
            i18n.phone(item["phone"]).replace(i18n.NBSP, " "),  # иначе Excel принял бы номер за число
            item["seats"],
            yes if item["first_time"] else "",
            t["st"][item["status"]],
            yes if item["paid"] else "",
            item["code"],
        ]
        for item in people
    )
    return "\ufeff" + file.getvalue()  # с этой отметкой Excel читает армянский и русский


# ---------- календарь ----------
def _event(trip: dict, club: dict, lang: str) -> dict:
    t = i18n.texts(lang)
    start, end = i18n.span(trip)
    details = [
        t["kind"][trip["kind"]],
        f"{t['meet']}: {trip['meet']}" if trip["meet"] else "",
        f"{t['price']}: {i18n.money(trip['price'])}" if trip["price"] else "",
        f"WhatsApp: +{i18n.digits(club['whatsapp'])}",
        f"Instagram: @{club['instagram']}",
    ]
    return {
        "title": f"aktivup: {i18n.tr(trip, 'name', lang)}",
        "start": f"{start:%Y%m%d}",
        "end": f"{end + timedelta(days=1):%Y%m%d}",  # в календарях день окончания не входит в событие
        "place": trip["meet"] or i18n.country(trip, lang),
        "details": "\n".join(line for line in details if line),
    }


def google_calendar(trip: dict, club: dict, lang: str) -> str:
    event = _event(trip, club, lang)
    return "https://calendar.google.com/calendar/render?" + urlencode(
        {
            "action": "TEMPLATE",
            "text": event["title"],
            "dates": f"{event['start']}/{event['end']}",
            "location": event["place"],
            "details": event["details"],
        },
        quote_via=quote,
    )


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,").replace("\n", r"\n")


def _fold(line: str) -> str:
    """Стандарт iCalendar: строка не длиннее 75 байт, продолжение начинается с пробела."""
    parts, size = [""], 0
    for ch in line:
        width = len(ch.encode())
        if size + width > 74:
            parts.append(" ")
            size = 1
        parts[-1] += ch
        size += width
    return "\r\n".join(parts)


def ics(trips: list[dict], club: dict, lang: str) -> str:
    """Файл календаря для iPhone, Outlook и остальных."""
    stamp = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//aktivup//site//HY", "X-WR-CALNAME:aktivup"]
    for trip in trips:
        event = _event(trip, club, lang)
        lines += [
            "BEGIN:VEVENT",
            f"UID:{trip['id']}@aktivup",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{event['start']}",
            f"DTEND;VALUE=DATE:{event['end']}",
            f"SUMMARY:{_escape(event['title'])}",
            f"LOCATION:{_escape(event['place'])}",
            f"DESCRIPTION:{_escape(event['details'])}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
