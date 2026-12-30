"""Простая страница для помощников клуба: добавить ивент или новость и править свои.

Помощник не видит заявок, имён и телефонов людей и не может менять чужие записи и настройки.
"""

from datetime import date, timedelta
from functools import wraps

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from .. import forms, i18n, images, limits, store

bp = Blueprint("events", __name__, url_prefix="/events")


def mark(helper: dict) -> str:
    """Отпечаток кода для сессии: сменили код — старые входы больше не действуют.

    С ключом сайта, потому что cookie может прочитать любой, у кого она есть, а отпечатки кодов
    должны знать только сайт и его база.
    """
    return store.sign("helper", helper["code_hash"]).hex()[:32]


def signed_in() -> dict | None:
    match session.get("helper"):
        case [int(row_id), str(known)]:
            helper = store.helper(row_id)
            if helper and helper["code_hash"] and known == mark(helper):
                return helper
    return None  # до 0.19.0 в сессии лежал сам код: такой помощник один раз войдёт заново


def helper_only(view):
    @wraps(view)
    def wrapper(**kwargs):
        g.helper = signed_in()
        if not g.helper:  # не вошёл, или клуб закрыл доступ
            session.pop("helper", None)
            return redirect(url_for("events.login"))
        return view(**kwargs)

    return wrapper


def done(message: str, texts: str = "ev"):
    flash(g.t[texts][message])
    return redirect(url_for(".index"), 303)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        limits.check("login", 10, 900)
        if helper := store.helper_by_code(request.form.get("code", "")):
            session["helper"] = [helper["id"], mark(helper)]
            store.helper_came(helper["id"])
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
    helper_id = g.helper["id"]
    return render_template(
        "events/index.html", events=store.trips_by(helper_id), news=store.news_by(helper_id)
    )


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
    if (image := store.delete_trip(trip_id)) is None:
        return done("hasbook")
    images.remove(store.unused(image))
    return done("deleted")


# ---------- новости ----------
@bp.route("/news/new", methods=["GET", "POST"])
@bp.route("/news/<post_id>", methods=["GET", "POST"])
@helper_only
def news(post_id=None):
    post = own_post(post_id) if post_id else None
    values, errors = post or {"image": ""}, {}
    if request.method == "POST":
        values, errors = forms.news(values)
        if not errors:
            images.remove(store.save_news(post, values if post else values | {"author_id": g.helper["id"]}))
            return done("saved") if post else done("added", "nw")
    page = render_template("events/news_form.html", post=post, v=values, errors=errors)
    return page, 422 if errors else 200


@bp.post("/news/<post_id>/delete")
@helper_only
def delete_news(post_id):
    own_post(post_id)
    images.remove(store.delete_news(post_id))
    return done("deleted")


# ---------- помощники ----------
def own(trip_id: str) -> dict:
    """Ивент этого помощника. Чужой не отличается от несуществующего."""
    event = store.trip(trip_id)
    if not event or event["author_id"] != g.helper["id"]:
        abort(404)
    return event


def own_post(post_id: str) -> dict:
    post = store.news_post(post_id)
    if not post or post["author_id"] != g.helper["id"]:
        abort(404)
    return post


def repeated(event: dict) -> dict:
    """Копия ивента на ближайшую будущую неделю, в тот же день."""
    keep = ("country", "country_other", "kind", "price", "capacity", "meet", "plan", "pack", "image")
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
    images.remove(store.save_trip(event, values))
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
