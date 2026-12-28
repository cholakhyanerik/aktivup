"""Проверка для сервера и мониторинга: может ли сайт прямо сейчас принять заявку."""

import sqlite3

from flask import Blueprint, Response, current_app

from .. import db, store

bp = Blueprint("health", __name__)


@bp.get("/healthz")
def healthz() -> Response:
    # эти таблицы нужны каждой странице: испорчена одна, и сайт не работает
    store.settings()
    store.trips()
    db.probe()
    return answer("ok", 200)


# Обработчик, а не try в самой странице: база может подвести и раньше, в ежедневной store.forget_old()
@bp.errorhandler(sqlite3.Error)
def broken(error: sqlite3.Error) -> Response:
    current_app.logger.error("healthz: %s", error)  # подробности только в журнал, страница открыта всем
    return answer("database error", 503)


def answer(text: str, status: int) -> Response:
    return Response(f"{text}\n", status, mimetype="text/plain", headers={"Cache-Control": "no-store"})
