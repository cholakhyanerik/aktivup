"""Команды: запуск сервера, пароль для управления и резервная копия."""

import os
import sqlite3
from pathlib import Path

import click
from flask import Flask, current_app
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

MIN_PASSWORD = 10


def init_app(app: Flask) -> None:
    app.cli.add_command(set_password)
    app.cli.add_command(make_backup)


@click.command("set-password")
@click.password_option(prompt="Новый пароль", confirmation_prompt="Ещё раз")
def set_password(password: str) -> None:
    """Задать пароль для /admin."""
    from . import store  # только внутри приложения, когда база уже открыта

    if len(password) < MIN_PASSWORD:
        raise click.ClickException(f"Нужно не меньше {MIN_PASSWORD} символов.")
    store.set_setting("password", generate_password_hash(password))
    click.echo("Готово. Вход: /admin")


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
    click.echo("Внутри имена и телефоны: храни копию в закрытом месте и удаляй старые.")


def main() -> None:
    """uv run aktivup: рабочий сервер на waitress (Windows, macOS, Linux)."""
    from waitress import serve

    from . import create_app

    host = os.environ.get("AKTIVUP_HOST", "127.0.0.1")
    port = int(os.environ.get("AKTIVUP_PORT", "8000"))
    app = create_app()
    print(f"Сайт: http://{host}:{port}   Управление: http://{host}:{port}/admin", flush=True)
    # waitress сам вырезает X-Forwarded-*; верить им или нет, решает ProxyFix в create_app
    serve(app, host=host, port=port, clear_untrusted_proxy_headers=False)
