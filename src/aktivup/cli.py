"""Команды: запуск сервера и пароль для управления."""

import os

import click
from flask import Flask
from werkzeug.security import generate_password_hash

MIN_PASSWORD = 10


def init_app(app: Flask) -> None:
    app.cli.add_command(set_password)


@click.command("set-password")
@click.password_option(prompt="Новый пароль", confirmation_prompt="Ещё раз")
def set_password(password: str) -> None:
    """Задать пароль для /admin."""
    from . import store  # только внутри приложения, когда база уже открыта

    if len(password) < MIN_PASSWORD:
        raise click.ClickException(f"Нужно не меньше {MIN_PASSWORD} символов.")
    store.set_setting("password", generate_password_hash(password))
    click.echo("Готово. Вход: /admin")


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
