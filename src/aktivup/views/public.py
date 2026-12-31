"""Страницы для посетителей."""

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from markupsafe import escape

from .. import i18n, limits, links, peaks, store

bp = Blueprint("public", __name__)

FILTERS = {"all": None, "am": {"am"}, "ge": {"ge"}, "tr": {"tr"}, "far": None}
NEAR = {"am", "ge", "tr"}


@bp.get("/")
def home():
    big = next((trip for trip in store.open_trips() if trip["date_from"] and not trip["full"]), None)
    posts, more = store.latest_news()
    return render_template(
        "home.html", next_trip=big, photos=store.photos(2), story=store.story(), posts=posts, more=more
    )


@bp.get("/hikes")
def hikes():
    trips, chosen = store.open_trips(), request.args.get("c", "all")
    if chosen not in FILTERS:
        chosen = "all"
    shown = trips
    if chosen == "far":
        shown = [trip for trip in trips if trip["country"] not in NEAR]
    elif chosen != "all":
        shown = [trip for trip in trips if trip["country"] in FILTERS[chosen]]
    marked = peaks.shown(trips)
    return render_template(
        "hikes.html",
        trips=shown,
        peaks=marked,
        picture=peaks.draw(marked) if marked else None,
        dated=any(trip["date_from"] for trip in trips),
        filters=FILTERS,
        chosen=chosen,
        gcal=gcal,
    )


@bp.get("/trip/<trip_id>")
def trip(trip_id):
    return render_template("trip.html", trip=open_trip(trip_id), gcal=gcal)


@bp.get("/trip/<trip_id>.ics")
def trip_ics(trip_id):
    item = open_trip(trip_id)
    if not item["date_from"]:
        abort(404)
    return calendar_file([item], f"aktivup-{trip_id}.ics")


@bp.get("/calendar.ics")
def calendar_ics():
    return calendar_file([item for item in store.open_trips() if item["date_from"]], "aktivup.ics")


@bp.route("/book", methods=["GET", "POST"])
def book():
    trips = store.open_trips()
    if not trips:
        return render_template("book.html", trips=[], trip=None, form={}, errors={}, mine=my_requests())
    if request.method == "GET":
        wanted = request.args.get("trip")
        chosen = next((item for item in trips if item["id"] == wanted), trips[0])
        return booking_page(trips, chosen, {"seats": 1}, {})

    form = {key: request.form.get(key, "").strip() for key in ("trip", "name", "phone", "seats", "channel")}
    form["first"] = "first" in request.form
    chosen = next((item for item in trips if item["id"] == form["trip"]), None)
    if not chosen:
        return booking_page(trips, trips[0], form, {"trip": g.t["err"]["trip"]}), 422
    errors = {}
    if not 2 <= len(form["name"]) <= 80:
        errors["name"] = g.t["err"]["name"]
    if not 10 <= len(i18n.digits(form["phone"])) <= 15 or len(form["phone"]) > 30:
        errors["phone"] = g.t["err"]["phone"]
    seats = int(form["seats"]) if form["seats"] in map(str, range(1, store.MAX_SEATS + 1)) else 1
    form["seats"] = seats
    if errors:
        return booking_page(trips, chosen, form, errors), 422
    if request.form.get("website"):  # скрытое поле, его заполняют только боты
        return redirect(url_for(".book"))
    limits.check("book", 8, 3600)
    channel = "ig" if form["channel"] == "ig" else "wa"
    try:
        item = store.book(
            chosen["id"],
            name=form["name"],
            phone=form["phone"],
            seats=seats,
            first_time=form["first"],
            channel=channel,
        )
    except store.NotEnoughSeats as error:
        errors["seats"] = g.t["err"]["seats"].format(n=error.free)
        return booking_page(trips, store.trip(chosen["id"]), form, errors), 422
    # не сами ссылки, а коды: без подписи сайта они ничего не открывают. Удалённые заявки отсюда уходят
    session["mine"] = [*(mine["code"] for mine in my_requests()), item["code"]][-10:]
    session.permanent = True
    return redirect(url_for(".my_request", token=store.request_token(item["code"])), 303)


@bp.get("/request/<token>")
def my_request(token):
    item = store.booking_by_token(token) or abort(404)
    trip_ = store.trip(item["trip_id"])
    text, club = links.request_text(item, trip_, g.lang), store.settings()
    return render_template(
        "request.html",
        item=item,
        token=token,
        trip=trip_,
        text=text,
        position=store.queue_position(item),
        wa_text=links.whatsapp(club["whatsapp"], text),
    )


@bp.post("/request/<token>/cancel")
def cancel(token):
    item = store.booking_by_token(token) or abort(404)
    if item["status"] != "off":  # второе нажатие клубу не новость
        store.set_status(item["id"], "off", told=False)
    return redirect(url_for(".my_request", token=token), 303)


@bp.get("/news")
def news():
    page = min(max(request.args.get("page", 1, type=int), 1), 10_000)
    posts, older = store.open_news(page)
    if page > 1 and not posts:
        abort(404)
    return render_template("news.html", posts=posts, number=page, older=older)


@bp.get("/news/<post_id>")
def news_post(post_id):
    post = store.news_post(post_id)
    if not post or post["hidden"]:
        abort(404)
    return render_template("post.html", post=post)


@bp.get("/gallery")
def gallery():
    return render_template("gallery.html", photos=store.photos())


@bp.get("/robots.txt")
def robots():
    """Личные страницы здесь не названы: их закрывает X-Robots-Tag, а его поиск видит, только если зайдёт."""
    if current_app.config["DEMO"]:
        lines = "User-agent: *", "Disallow: /"
    else:
        lines = "User-agent: *", "Disallow: /lang/", f"Sitemap: {url_for('.sitemap', _external=True)}"
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    if current_app.config["DEMO"]:
        abort(404)
    urls = [url_for(f".{page}", _external=True) for page in ("home", "hikes", "book", "news", "gallery")]
    urls += [url_for(".trip", trip_id=item["id"], _external=True) for item in store.open_trips()]
    urls += [url_for(".news_post", post_id=post_id, _external=True) for post_id in store.open_news_ids()]
    rows = "".join(f"<url><loc>{escape(url)}</loc></url>\n" for url in urls)
    schema = "http://www.sitemaps.org/schemas/sitemap/0.9"
    body = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="{schema}">\n{rows}</urlset>\n'
    return Response(body, mimetype="application/xml")


@bp.get("/lang/<code>")
def language(code):
    session["lang"] = i18n.pick(code)
    session.permanent = True
    back = request.args.get("next", "/")
    # только адреса этого сайта: //чужой.сайт и /\чужой.сайт не пропускаем
    safe = back.startswith("/") and not back.startswith(("//", "/\\"))
    return redirect(back if safe else "/")


@bp.get("/uploads/<name>")
def upload(name):
    response = send_from_directory(current_app.config["UPLOADS"], name, max_age=31536000)
    response.cache_control.s_maxage = 3600  # иначе Cloudflare год показывал бы фото, которое клуб удалил
    return response


# ---------- помощники ----------
def open_trip(trip_id: str) -> dict:
    item = store.trip(trip_id)
    if not item or not item["open"]:
        abort(404)
    return item


def gcal(item: dict) -> str:
    return links.google_calendar(item, store.settings(), g.lang)


def calendar_file(trips: list[dict], name: str) -> Response:
    body = links.ics(trips, store.settings(), g.lang)
    return Response(
        body, mimetype="text/calendar", headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


def my_requests() -> list[dict]:
    items = store.bookings_by_codes(session.get("mine", []))
    return [item | {"token": store.request_token(item["code"])} for item in items]


def booking_page(trips: list[dict], chosen: dict, form: dict, errors: dict) -> str:
    limit = min(store.MAX_SEATS, chosen["free"] or store.MAX_SEATS)
    return render_template(
        "book.html",
        trips=trips,
        trip=chosen,
        form=form,
        errors=errors,
        limit=limit,
        kept=i18n.kept(chosen, store.kept_days(chosen), g.lang),
        mine=my_requests(),
    )
