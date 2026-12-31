"""Управление для клуба: заявки, походы, новости, фото, рассказ о клубе, настройки."""

import re
from functools import wraps

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    g,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from .. import forms, i18n, images, limits, links, store

bp = Blueprint("admin", __name__, url_prefix="/admin")

STATUSES = ("new", "ok", "wait", "off")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", re.ASCII)


def signed_in() -> bool:
    # отпечаток пароля в сессии: сменили пароль — старые входы больше не действуют
    return bool(session.get("admin")) and session["admin"] == password_mark()


def club_only(view):
    @wraps(view)
    def wrapper(**kwargs):
        if not signed_in():
            session.pop("admin", None)
            return redirect(url_for("admin.login"))
        return view(**kwargs)

    return wrapper


def password_mark() -> str:
    return store.settings().get("password", "")[-16:]


def done(endpoint: str, message: str = "saved", **values):
    flash(g.t["adm"][message])
    return redirect(url_for(endpoint, **values), 303)


# ---------- вход ----------
@bp.route("/login", methods=["GET", "POST"])
def login():
    saved = store.settings().get("password")
    if request.method == "POST" and saved:
        limits.check("login", 10, 900)
        if check_password_hash(saved, request.form.get("password", "")):
            session["admin"] = password_mark()
            return redirect(url_for(".bookings"), 303)
        flash(g.t["adm"]["bad"])
    return render_template("admin/login.html", has_password=bool(saved))


@bp.post("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("public.home"), 303)


# ---------- заявки ----------
@bp.get("/")
@club_only
def bookings():
    payment, groups = store.settings()["payment"], []
    everything = store.trips()
    for trip in everything:
        if not trip["requests"]:
            continue
        items, position = store.bookings(trip["id"]), 0
        for item in items:
            position += item["status"] == "wait"
            if not item["phone"]:  # срок хранения вышел, писать некому
                continue
            text = links.reply_text(item, trip, payment, position, g.lang)
            item["reply"] = links.whatsapp(item["phone"], text)
        groups.append({"trip": trip, "items": items, "next": store.next_in_queue(trip, items)})
    choices = [trip for trip in everything if not trip["past"]]
    page = render_template(
        "admin/bookings.html",
        groups=groups,
        trips=choices,
        fresh=not everything,
        statuses=STATUSES,
        stuck=store.mail_stuck(),
    )
    return private(make_response(page))


@bp.post("/bookings")
@club_only
def add_booking():
    form = request.form
    trip = store.trip(form.get("trip", "")) or abort(404)
    name, phone, seats = (
        form.get("name", "").strip()[:80],
        form.get("phone", "").strip()[:30],
        forms.number("seats") or 1,
    )
    if not name or not i18n.digits(phone):
        return redirect(url_for(".bookings"), 303)
    try:
        store.book(trip["id"], name=name, phone=phone, seats=seats, first_time="first" in form)
    except store.NotEnoughSeats:
        return done(".bookings", "nospots")
    return done(".bookings")


@bp.post("/bookings/<int:row_id>")
@club_only
def change_booking(row_id):
    item = store.booking(row_id) or abort(404)
    status = request.form.get("status", item["status"])
    if status not in STATUSES:
        abort(404)
    if request.form.get("was", item["status"]) != item["status"]:
        # пока страница была открыта, человек отменил заявку: прежний статус вернул бы её
        return done(".bookings", "changed", _anchor=f"b{row_id}")
    try:
        store.set_status(row_id, status)
    except store.NotEnoughSeats:
        return done(".bookings", "nospots")
    if "row" in request.form:  # форма строки целиком; у кнопки «Дать место» отметки об оплате нет
        store.set_paid(row_id, "paid" in request.form)
    return done(".bookings", _anchor=f"b{row_id}")


@bp.post("/bookings/<int:row_id>/delete")
@club_only
def delete_booking(row_id):
    store.delete_booking(row_id)
    return done(".bookings", "deleted")


# ---------- походы ----------
@bp.get("/trips")
@club_only
def trips():
    return render_template("admin/trips.html", trips=store.trips())


@bp.route("/trips/new", methods=["GET", "POST"])
@bp.route("/trips/<trip_id>", methods=["GET", "POST"])
@club_only
def trip(trip_id=None):
    current = (store.trip(trip_id) or abort(404)) if trip_id else None
    values = current or {"country": "am", "kind": "day", "held": 0, "image": ""}
    if request.method == "GET":
        return trip_form(current, values)
    values = read_trip(values)
    if not values["name_hy"] or not forms.good_dates(values["date_from"], values["date_to"]):
        flash(g.t["adm"]["badtrip"])
        return trip_form(current, values), 422
    if values["peak"] and (empty := [field for field in ("date_from", "height") if not values[field]]):
        return trip_form(current, values, dict.fromkeys(empty, g.t["adm"]["badpeak"])), 422
    if current and current["requests"] and current["date_from"] and not values["date_from"]:
        # без даты срок пошёл бы от заявки, и телефоны стёрлись бы раньше самого похода
        return trip_form(current, values, {"date_from": g.t["adm"]["keepdate"]}), 422
    upcoming = current and current["requests"] and not current["past"]
    if upcoming and values["date_to"] and values["date_to"] < store.today().isoformat():
        flash(g.t["ev"]["past_date"])  # опечатка в годе стёрла бы телефоны записавшихся
        return trip_form(current, values), 422
    try:
        values["image"] = forms.picture(values["image"], values["kind"])
    except images.BadImage:
        flash(g.t["adm"]["badimage"])
        return trip_form(current, values), 422
    images.remove(store.save_trip(current, values))
    return done(".trips")


@bp.post("/trips/<trip_id>/delete")
@club_only
def delete_trip(trip_id):
    if (image := store.delete_trip(trip_id)) is None:
        return done(".trip", "hasbook", trip_id=trip_id)
    images.remove(store.unused(image))
    return done(".trips", "deleted")


@bp.get("/trips/<trip_id>/people")
@club_only
def people(trip_id):
    """Список участников, чтобы напечатать его или проверить людей у автобуса."""
    trip = store.trip(trip_id) or abort(404)
    page = render_template("admin/people.html", trip=trip, people=store.participants(trip_id))
    return private(make_response(page))


@bp.get("/trips/<trip_id>/people/table")  # не .csv в конце: такие адреса Cloudflare кладёт в общий кэш
@club_only
def people_table(trip_id):
    trip = store.trip(trip_id) or abort(404)
    file = Response(links.table(store.participants(trip_id), g.lang), mimetype="text/csv")
    file.headers["Content-Disposition"] = f'attachment; filename="aktivup-{trip["date_from"] or trip_id}.csv"'
    return private(file)


def private(response: Response) -> Response:
    """Имена и телефоны не должны оставаться ни в браузере, ни по пути к нему."""
    response.cache_control.no_store = True
    return response


def trip_form(current, values, errors=None):
    return render_template(
        "admin/trip_form.html",
        current=current,
        v=values,
        errors=errors or {},
        countries=i18n.COUNTRIES,
        kinds=forms.KINDS,
    )


def read_trip(old: dict) -> dict:
    names = {f"name_{lang}": forms.text(f"name_{lang}", 80) for lang in i18n.LANGS}
    return (
        names
        | forms.trip_basics()
        | {
            "height": forms.number("height"),
            "held": forms.number("held") or 0,
            "hidden": "hidden" in request.form,
            "peak": "peak" in request.form,
            "image": old["image"],
        }
    )


# ---------- новости ----------
@bp.get("/news")
@club_only
def news():
    return render_template("admin/news.html", posts=store.all_news())


@bp.route("/news/new", methods=["GET", "POST"])
@bp.route("/news/<post_id>", methods=["GET", "POST"])
@club_only
def news_post(post_id=None):
    post = (store.news_post(post_id) or abort(404)) if post_id else None
    values, errors = post or {"image": ""}, {}
    if request.method == "POST":
        values, errors = forms.news(values)
        values["hidden"] = "hidden" in request.form
        if not errors:
            images.remove(store.save_news(post, values))
            return done(".news")
    return render_template("admin/news_form.html", post=post, v=values, errors=errors), 422 if errors else 200


@bp.post("/news/<post_id>/delete")
@club_only
def delete_news(post_id):
    images.remove(store.delete_news(post_id))
    return done(".news", "deleted")


# ---------- помощники ----------
@bp.route("/helpers", methods=["GET", "POST"])
@club_only
def helpers():
    if request.method == "POST":
        if not (name := forms.text("name", 60)):
            return redirect(url_for(".helpers"), 303)
        return show_code(*store.add_helper(name))
    return render_template("admin/helpers.html", helpers=store.helpers())


@bp.post("/helpers/<int:row_id>")
@club_only
def change_helper(row_id):
    helper = store.helper(row_id) or abort(404)
    action = request.form.get("action")
    if action == "code":  # новый код сразу закрывает вход по старому
        return show_code(helper["name"], store.renew_helper(row_id))
    if action == "close":
        store.close_helper(row_id)
    return done(".helpers")


def show_code(name: str, code: str):
    """Код показываем один раз: в базе лежит только его отпечаток."""
    message = g.t["adm"]["h_msg"].format(name=name, url=url_for("events.index", _external=True), code=code)
    return render_template("admin/helpers.html", helpers=store.helpers(), message=message)


# ---------- фото ----------
@bp.route("/photos", methods=["GET", "POST"])
@club_only
def photos():
    if request.method == "GET":
        return render_template("admin/photos.html", photos=store.photos())
    files = [file for file in request.files.getlist("photos") if file.filename]
    if len(files) > images.MAX_PHOTOS:
        abort(413)
    for file in files:
        try:
            store.add_photo(images.save(file))
        except images.BadImage:
            return done(".photos", "badimage")
    return done(".photos")


@bp.post("/photos/<int:row_id>")
@club_only
def change_photo(row_id):
    action = request.form.get("action")
    if action == "delete":
        images.remove(store.delete_photo(row_id))
        return done(".photos", "deleted")
    if action == "first":
        store.make_first(row_id)
    if action == "second":
        store.make_second(row_id)
    captions = {
        f"caption_{lang}": request.form.get(f"caption_{lang}", "").strip()[:80] for lang in i18n.LANGS
    }
    store.save_captions(row_id, captions)
    return done(".photos")


# ---------- рассказ о клубе ----------
@bp.route("/story", methods=["GET", "POST"])
@club_only
def story():
    """Часть главной страницы: заголовок, два текста и фото рядом с ними."""
    current, errors = store.story(), {}
    values = current
    if request.method == "POST":
        values, errors = forms.story(current)
        if not errors:
            images.remove(store.save_story(current, values))
            return done(".story")
    second = next((photo["file"] for photo in store.photos(2)[1:]), "")
    page = render_template("admin/story.html", v=values, errors=errors, second=second)
    return page, 422 if errors else 200


# ---------- настройки ----------
@bp.route("/settings", methods=["GET", "POST"])
@club_only
def settings():
    if request.method == "GET":
        return settings_form()
    if len(phone := i18n.digits(request.form.get("whatsapp", ""))) >= 10:
        store.set_setting("whatsapp", phone)
    # принимаем и ник, и @ник, и ссылку на профиль
    name = request.form.get("instagram", "").strip().split("instagram.com/")[-1].lstrip("@")
    if name := name.split("/")[0].split("?")[0]:
        store.set_setting("instagram", name[:60])
    store.set_setting("payment", request.form.get("payment", "").strip()[:400])
    return done(".settings")


@bp.route("/settings/mail", methods=["GET", "POST"])  # GET: со страницы с ошибкой сменили язык
@club_only
def mail():
    """Куда писать о заявках. Пустое поле: никуда."""
    address = forms.text("mail", 254)
    if address and not EMAIL.fullmatch(address):
        return settings_form(wrong=address), 422
    if request.method == "POST":
        limits.check("mail", 10, 3600)  # на каждый новый адрес уходит письмо
        store.set_mail(address, url_for(".bookings", _external=True), g.lang)
        flash(g.t["adm"]["saved"])
    return redirect(url_for(".settings", _anchor="f-mail"), 303)


def settings_form(wrong: str = "") -> str:
    """wrong: адрес почты, который не подошёл. Остаётся в поле, чтобы его исправить."""
    return render_template(
        "admin/settings.html",
        period=store.KEEP_DAYS,
        days=store.keep_days(),
        letters="LETTERS" in current_app.config,
        stuck=store.mail_stuck(),
        wrong=wrong,
    )


@bp.post("/settings/keep")
@club_only
def keep():
    """Срок хранения имён и телефонов. Пустое поле: сайт сам ничего не удаляет."""
    days = forms.number("keep_days")
    if forms.text("keep_days", 10) and days not in store.KEEP_DAYS:
        flash(g.t["adm"]["badkeep"].format(min=store.KEEP_DAYS[0], max=store.KEEP_DAYS[-1]))
        return redirect(url_for(".settings"), 303)
    store.set_setting("keep_days", str(days or ""))
    store.forget_old()
    return done(".settings")
