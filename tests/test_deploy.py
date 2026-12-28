"""Файлы службы для сервера и проверка живого сайта."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import check_live
import pytest

DEPLOY = Path(__file__).parents[1] / "deploy"


@pytest.mark.skipif(not shutil.which("systemd-analyze"), reason="systemd есть только в Linux")
def test_systemd_understands_every_line(tmp_path):
    """Опечатку в названии настройки systemd молча пропускает, и защита или перезапуск не работают."""
    for unit in DEPLOY.iterdir():
        # программ с сервера здесь нет, а systemd проверяет и их
        text = re.sub(r"(?m)^ExecStart=/\S+", f"ExecStart={sys.executable}", unit.read_text(encoding="utf-8"))
        (tmp_path / unit.name).write_text(text, encoding="utf-8")
    units = sorted(map(str, tmp_path.iterdir()))
    result = subprocess.run(["systemd-analyze", "verify", *units], capture_output=True, text=True)
    about_us = [line for line in result.stderr.splitlines() if "aktivup" in line]
    assert len(units) == 4 and about_us == [], result.stderr


def test_check_asks_a_page_that_exists(visitor):
    text = (DEPLOY / "aktivup-health.service").read_text(encoding="utf-8")
    path = text.partition("${AKTIVUP_PORT}")[2].split()[0]
    assert visitor.get(path).text == "ok\n"


def test_live_check_understands_our_pages(real_server, monkeypatch):
    """Туннеля здесь нет: его заголовки присылаем сами, поэтому перехода на https тоже нет."""
    results = []

    def ask(server):
        headers = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "198.51.100.7"}
        site = check_live.Site(f"http://127.0.0.1:{server.effective_port}", headers)
        results.append(dict(check_live.checks(site)))

    monkeypatch.setenv("AKTIVUP_PROXY", "1")
    real_server(ask)
    monkeypatch.setenv("AKTIVUP_PROXY", "0")
    real_server(ask)
    behind, plain = ([name for name, good in result.items() if not good] for result in results)
    assert behind == ["http leads to https"]
    assert len(plain) == 3, "без AKTIVUP_PROXY=1 нет ещё заголовка https и защищённой cookie"
