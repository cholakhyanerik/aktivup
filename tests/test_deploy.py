"""Файлы службы для сервера."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

DEPLOY = Path(__file__).parents[1] / "deploy"


@pytest.mark.skipif(not shutil.which("systemd-analyze"), reason="systemd есть только в Linux")
def test_systemd_understands_every_line(tmp_path):
    """Опечатку в названии настройки systemd молча пропускает, и защита или перезапуск не работают."""
    for unit in DEPLOY.iterdir():
        text = unit.read_text(encoding="utf-8").replace("/opt/aktivup/.venv/bin/aktivup", sys.executable)
        (tmp_path / unit.name).write_text(text, encoding="utf-8")
    units = sorted(map(str, tmp_path.iterdir()))
    result = subprocess.run(["systemd-analyze", "verify", *units], capture_output=True, text=True)
    about_us = [line for line in result.stderr.splitlines() if "aktivup" in line]
    assert len(units) == 3 and about_us == [], result.stderr


def test_check_asks_a_page_that_exists(visitor):
    text = (DEPLOY / "aktivup-health.service").read_text(encoding="utf-8")
    path = text.partition("${AKTIVUP_PORT}")[2].split()[0]
    assert visitor.get(path).text == "ok\n"
