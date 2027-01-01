"""Сайт хайкинг-клуба: походы, бронь, галерея и управление."""

import os
import secrets
import sqlite3
from pathlib import Path

from flask import Flask, abort, current_app, g, render_template, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

from . import cli, db, i18n, images, links, store
from .views import admin, events, health, public

# только свои файлы; {nonce} пропускает <style> с ключом этой страницы
CSP = (
    "default-src 'self'; style-src 'self'{nonce}; object-src 'none'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'self'"
)
YEAR = 365 * 24 * 3600
SEEN = "changes"  # cookie: о каком обновлении человек уже знает. Её ставит сервер, свои Safari хранит неделю
# Есть у каждого ответа. В Cloudflare файлам из static/ их даёт _headers, фото из R2 — worker/entry.py
HEADERS = {
    "Content-Security-Policy": CSP.format(nonce=""),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def data_dir() -> Path:
    """Папка для базы, загруженных фото и секретного ключа.

    Вне проекта: из его папки имена и телефоны ушли бы в закрытую копию на Google Диск.
    """
    if custom := os.environ.get("AKTIVUP_DATA"):
        return Path(custom).expanduser().resolve()
    root = Path(__file__).resolve().parents[2]
    old = (root if (root / "pyproject.toml").exists() else Path.cwd()) / "instance"  # так было до 1.4.1
    new = Path.home() / ".aktivup"
    # есть обе: прежняя версия, запущенная на минуту, оставила бы в проекте пустую базу, и сайт открыл бы её
    return old if (old / "aktivup.db").exists() and not (new / "aktivup.db").exists() else new


def secret_key(folder: Path) -> str:
    """Ключ для сессий. Создаётся при первом запуске и дальше не меняется."""
    file = folder / "secret_key"
    if not file.exists():
        file.write_text(secrets.token_hex(32), encoding="ascii")
        file.chmod(0o600)
    return file.read_text(encoding="ascii").strip()


def create_app(config: dict | None = None) -> Flask:
    app, config = Flask(__name__), config or {}
    folder = Path(config.get("DATA_DIR") or data_dir())
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)  # внутри имена и телефоны
    (folder / "uploads").mkdir(exist_ok=True)

    behind_proxy = os.environ.get("AKTIVUP_PROXY", "0") == "1"
    app.config.update(
        DATA_DIR=folder,
        DATABASE=folder / "aktivup.db",
        UPLOADS=folder / "uploads",
        SECRET_KEY=config.get("SECRET_KEY") or secret_key(folder),
        DEMO=os.environ.get("AKTIVUP_DEMO", "1") != "0",
        MAX_CONTENT_LENGTH=40 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=behind_proxy,
    )
    app.config.update(config)
    if behind_proxy:
        # X-Forwarded-Host не берём: его может прислать посетитель, а туннель и так передаёт Host
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    # в имени шрифта есть версия, поэтому браузер может хранить его год; стили и скрипт проверяет каждый раз
    app.get_send_file_max_age = lambda name: YEAR if name and name.endswith(".woff2") else None
    app.log_exception = lambda exc_info: log_error(app, exc_info)

    db.init_app(app)
    cli.init_app(app)
    app.register_blueprint(public.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(events.bp)
    app.register_blueprint(health.bp)

    forgotten = None

    @app.before_request
    def forget():
        """Раз в день, с первым запросом: ни cron, ни второго процесса у сайта нет."""
        nonlocal forgotten
        if forgotten != (today := store.today()):
            try:
                store.forget_old()
            except sqlite3.OperationalError as error:  # база занята или только для чтения: страницы важнее
                app.logger.error("Имена не стёрты, попробуем со следующим запросом: %s", error)
            else:
                forgotten = today

    @app.before_request
    def prepare():
        g.lang = i18n.pick(session.get("lang"))
        g.t = i18n.texts(g.lang)
        g.newcomer = SEEN not in request.cookies and not session  # до страницы: форма на ней начнёт сессию
        if request.method == "POST":
            # werkzeug ограничивает поля только в форме с файлами: два мегабайта «a&a&a…» заняли бы 80 МБ
            simple = request.mimetype != "multipart/form-data"
            if simple and (request.content_length or 0) > request.max_form_memory_size:
                abort(413)
            sent, known = request.form.get("csrf", ""), session.get("csrf", "")
            if not known or not secrets.compare_digest(sent, known):
                abort(400, g.t["err"]["csrf"])

    @app.context_processor
    def common():
        club = store.settings()
        return {
            "t": g.t,
            "lang": g.lang,
            "langs": i18n.LANGS,
            "all_texts": i18n.texts,
            "club": club,
            "wa": links.whatsapp(club["whatsapp"]),
            "ig": links.instagram(club["instagram"]),
            "demo": app.config["DEMO"],
            "csrf": csrf_token,
            "nonce": style_nonce,
            "changes": i18n.changes(),
            "changes_are_new": changes_are_new,
            "is_admin": bool(session.get("admin")),
            "is_helper": bool(session.get("helper")),
        }

    app.jinja_env.filters.update(
        money=i18n.money,
        phone=i18n.phone,
        dial=lambda number: f"+{i18n.digits(number)}",
        dates=lambda trip: i18n.dates(trip, g.lang),
        years=i18n.years,
        years_of=lambda trips: i18n.years(*trips),
        days=lambda trip: i18n.days(trip, g.lang),
        spots=lambda n: i18n.spots(n, g.lang),
        left=lambda trip: i18n.left(trip, g.lang),
        tr=lambda row, field: i18n.tr(row, field, g.lang),
        written_in=lambda row, field: i18n.written_in(row, field, g.lang),
        full_date=lambda day: i18n.full_date(day, g.lang),
        country=lambda trip: i18n.country(trip, g.lang),
        photo=links.photo,
        preview=links.preview,
        linked=links.linked,
    )

    # пишем рядом с полем для фото: в горах обидно узнать об этом после долгой отправки
    together = app.config["MAX_CONTENT_LENGTH"] // 1024**2
    app.jinja_env.globals["photo_limits"] = {
        "n": images.MAX_PHOTOS,
        "mb": together,
        "one": min(images.MAX_PHOTO_MB, together),
    }

    @app.after_request
    def headers(response):
        if "nonce" in g:
            response.headers["Content-Security-Policy"] = CSP.format(nonce=f" 'nonce-{g.nonce}'")
        if response.mimetype == "text/html" and (g.get("newcomer") or "told" in g):
            newest = i18n.changes()[0]["version"]
            response.set_cookie(
                SEEN, newest, max_age=YEAR, secure=behind_proxy, httponly=True, samesite="Lax"
            )
        for name, value in HEADERS.items():
            response.headers.setdefault(name, value)
        # год только https; без includeSubDomains: про другие сайты домена мы ничего не знаем
        if behind_proxy and request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", f"max-age={YEAR}")
        if app.config["DEMO"] or request.path.startswith(("/admin", "/events", "/request")):
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    for status in (400, 404, 405, 413, 429):
        app.register_error_handler(status, error_page)
    app.register_error_handler(500, broken_page)
    return app


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


def style_nonce() -> str:
    """Одноразовый ключ для <style>: без него браузер такой блок не применит."""
    if "nonce" not in g:
        g.nonce = secrets.token_urlsafe(16)
    return g.nonce


def changes_are_new() -> bool:
    """Откроет ли страница «Что нового» сама: каждому один раз, а новичку рассказывать не о чем."""
    if g.newcomer or request.cookies.get(SEEN) == i18n.changes()[0]["version"]:
        return False
    g.told = True
    return True


def error_page(error):
    err = g.t["err"]
    title, text = {
        404: (err["404"], err["404p"]),
        405: (err["405"], err["405p"]),
        413: (err["413"], err["413p"].format(mb=current_app.config["MAX_CONTENT_LENGTH"] // 1024**2)),
        429: (err["many"], ""),
    }.get(error.code, (error.description, ""))
    form = error.code == 413 and request.url_rule and "GET" in request.url_rule.methods
    back = request.full_path.rstrip("?") if form else None  # сюда же, где человек выбирал фото
    page = render_template("error.html", title=title, text=text, code=error.code, back=back)
    return page, error.code, {"Allow": ", ".join(error.valid_methods)} if error.code == 405 else {}


def log_error(app: Flask, exc_info) -> None:
    """В журнал идёт вид адреса, а не он сам: по личной ссылке /request/… открылась бы чужая заявка."""
    app.logger.error("Exception on %s [%s]", request.url_rule, request.method, exc_info=exc_info)


def broken_page(_error):
    """Сломаться могла и база, поэтому без render_template: он берёт из неё контакты клуба для шапки."""
    lang = i18n.pick(session.get("lang"))
    page = current_app.jinja_env.get_template("broken.html")
    return page.render(t=i18n.texts(lang), lang=lang), 500
