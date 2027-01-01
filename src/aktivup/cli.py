"""Команды: запуск сервера, пароль для управления, резервная копия и восстановление."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from zipfile import BadZipFile

import click
from flask import Flask, current_app
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

MIN_PASSWORD = 10


def init_app(app: Flask) -> None:
    app.cli.add_command(set_password)
    app.cli.add_command(make_backup)
    app.cli.add_command(restore_backup)


@click.command("set-password")
@click.password_option(prompt="Новый пароль", confirmation_prompt="Ещё раз")
@with_appcontext
def set_password(password: str) -> None:
    """Задать пароль для /admin."""
    from . import store  # только внутри приложения, когда база уже открыта

    if len(password) < MIN_PASSWORD:
        raise click.ClickException(f"Нужно не меньше {MIN_PASSWORD} символов.")
    store.set_setting("password", generate_password_hash(password))
    # без AKTIVUP_DATA команда возьмёт другую базу, а у сайта останется прежний пароль: пусть это будет видно
    click.echo(f"Готово. База: {current_app.config['DATABASE']}. Вход: /admin")


@click.command("backup")
@click.argument("folder", required=False, type=click.Path(file_okay=False))
@with_appcontext
def make_backup(folder: str | None) -> None:
    """Сложить базу и фото в один zip. Сайт можно не останавливать.

    FOLDER: куда положить копию. По умолчанию backups/ в папке с данными.
    """
    from . import backup, store

    if folder == "":  # пустая переменная в скрипте: копия с телефонами легла бы в текущую папку
        raise click.BadParameter("пустой путь к папке")
    try:
        file = backup.save(Path(folder) if folder else None)
    except (OSError, sqlite3.Error) as error:
        raise click.ClickException(f"Копия не сделана: {error}") from error
    click.echo(f"Готово: {file} ({file.stat().st_size / 1024:.0f} КБ)")
    # без --env-file команда возьмёт другую базу: пусть это будет видно
    requests = sum(trip["requests"] for trip in store.trips())
    click.echo(f"База: {current_app.config['DATABASE']}, заявок: {requests}")
    click.echo("Внутри имена и телефоны: храни копию в закрытом месте и удали через 30 дней.")
    click.echo("Этот срок сайт обещает людям при бронировании.")


@click.command("restore")
@click.argument("file", type=click.Path(exists=True, dir_okay=False))
@click.option("--yes", is_flag=True, help="Не спрашивать.")
@with_appcontext
def restore_backup(file: str, yes: bool) -> None:
    """Вернуть базу и фото из копии, которую сделала команда backup.

    Нынешние данные сначала сохраняются в такую же копию. На это время останови сайт.
    """
    from . import backup, db, store

    try:
        backup.check(db.get())
    except sqlite3.Error as error:
        folder = current_app.config["DATA_DIR"]
        raise click.ClickException(
            f"Повреждена нынешняя база, а не копия. Убери файлы aktivup.db* из {folder} и повтори."
        ) from error
    try:
        with backup.unzip(file) as archive, closing(backup.read(archive)) as copy:
            [requests] = copy.execute("SELECT COUNT(*) FROM bookings").fetchone()
            now = sum(trip["requests"] for trip in store.trips())
            click.echo(f"База: {current_app.config['DATABASE']}")
            click.echo(f"Заявок сейчас: {now}, в копии: {requests}")
            click.echo("Вернутся и удалённые с тех пор заявки и фото, и прежние пароль и коды помощников.")
            click.echo("Меняли их из-за утечки? Сразу после восстановления поменяй ещё раз.")
            if not yes:
                click.confirm("Заменить все данные сайта данными из копии?", abort=True)
            photos, expected = backup.restore(archive, copy)
    except (OSError, sqlite3.Error, BadZipFile) as error:
        raise click.ClickException(f"Восстановить не удалось: {error}") from error
    click.echo(f"Готово. Заявок: {requests}, фото: {photos} из {expected}")


def main() -> None:
    """uv run aktivup: рабочий сервер на waitress (Windows, macOS, Linux)."""
    from waitress import serve

    from . import create_app

    host = os.environ.get("AKTIVUP_HOST", "127.0.0.1")
    port = int(os.environ.get("AKTIVUP_PORT", "8000"))
    app = create_app()
    print(f"Сайт: http://{host}:{port}   Управление: http://{host}:{port}/admin", flush=True)
    print(f"Данные: {app.config['DATA_DIR']}", flush=True)
    # waitress сам вырезает X-Forwarded-*; верить им или нет, решает ProxyFix в create_app
    # Туннель держит до 100 открытых соединений. При обычном пределе 100 проверка /healthz не получила бы
    # ответа и перезапустила бы рабочий сайт
    serve(app, host=host, port=port, clear_untrusted_proxy_headers=False, connection_limit=500)
