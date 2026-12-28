"""Простая страница для помощников клуба: добавить ивент и править свои.

Помощник не видит заявок, имён и телефонов людей и не может менять чужие походы и настройки.
"""

from datetime import date, timedelta
from functools import wraps

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from .. import forms, i18n, images, limits, store

bp = Blueprint("events", __name__, url_prefix="/events")


def helper_only(view):
    @wraps(view)
    def wrapper(**kwargs):
        g.helper = store.helper_by_code(session.get("helper", ""))
        if not g.helper:  # не вошёл, или клуб закрыл доступ
            session.pop("helper", None)
            return redirect(url_for("events.login"))
        return view(**kwargs)

    return wrapper


def done(message: str):
    flash(g.t["ev"][message])
    return redirect(url_for(".index"), 303)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        limits.check("login", 10, 900)
        code = store.clean_code(request.form.get("code", ""))
        if store.helper_by_code(code):
            session["helper"] = code
            return redirect(url_for(".index"), 303)
        flash(g.t["ev"]["bad"])
    return render_template("events/login.html")


@bp.post("/logout")
def logout():
    session.pop("helper", None)
    return redirect(url_for("public.home"), 303)


@bp.get("/")
@helper_only
def index():
    return render_template("events/index.html", events=store.trips_by(g.helper["id"]))


@bp.route("/new", methods=["GET", "POST"])
@helper_only
def new():
    values = {"country": "am", "kind": "day", "image": ""}
    if source := request.args.get("from"):
        values = repeated(own(source))
    return event_form(None, values) if request.method == "GET" else save(None, values)


@bp.route("/<trip_id>", methods=["GET", "POST"])
@helper_only
def edit(trip_id):
    event = own(trip_id)
    if event["past"] and event["requests"]:  # новая дата продлила бы хранение телефонов
        return done("over")
    return event_form(event, event) if request.method == "GET" else save(event, event)


@bp.post("/<trip_id>/delete")
@helper_only
def delete(trip_id):
    own(trip_id)
    return done("deleted" if store.delete_trip(trip_id) else "hasbook")


# ---------- помощники ----------
def own(trip_id: str) -> dict:
    """Ивент этого помощника. Чужой не отличается от несуществующего."""
    event = store.trip(trip_id)
    if not event or event["author_id"] != g.helper["id"]:
        abort(404)
    return event


def repeated(event: dict) -> dict:
    """Копия ивента на ближайшую будущую неделю, в тот же день."""
    keep = ("country", "country_other", "kind", "price", "capacity", "meet", "plan", "image")
    values = {key: event[key] for key in keep} | {"title": i18n.tr(event, "name", g.lang)}
    if event["date_from"]:
        start, end = i18n.span(event)
        shift = timedelta(days=7)
        while start + shift <= store.today():
            shift += timedelta(days=7)
        values |= {"date_from": (start + shift).isoformat(), "date_to": (end + shift).isoformat()}
    return values


def save(event: dict | None, old: dict):
    values = forms.trip_basics()
    title, texts = forms.text("title", 80), g.t["ev"]
    problem = None
    if not title:
        problem = texts["need_title"]
    elif not values["date_from"] or not forms.good_dates(values["date_from"], values["date_to"]):
        problem = texts["need_date"]
    elif date.fromisoformat(values["date_to"]) < store.today():
        problem = texts["past_date"]
    if not problem:
        try:
            values["image"] = forms.picture(old["image"], values["kind"])
        except images.BadImage:
            problem = g.t["adm"]["badimage"]
    if problem:
        flash(problem)
        return event_form(event, values | {"title": title, "image": old["image"]}), 422

    if not event:
        # название на одном языке: остальные страницы покажут его же, пока клуб не добавит перевод
        store.save_trip(None, values | {"name_hy": title, "author_id": g.helper["id"]})
        return done("added")
    if title != i18n.tr(event, "name", g.lang):
        values[f"name_{g.lang}"] = title
    store.save_trip(event["id"], values)
    return done("saved")


def event_form(event: dict | None, values: dict):
    title = values.get("title", i18n.tr(event, "name", g.lang) if event else "")
    return render_template(
        "events/form.html",
        event=event,
        v=values,
        title=title,
        countries=i18n.COUNTRIES,
        kinds=forms.KINDS,
        today=store.today().isoformat(),
    )
