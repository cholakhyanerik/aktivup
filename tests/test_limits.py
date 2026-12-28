from collections import defaultdict, deque
from types import SimpleNamespace

import pytest

from aktivup import limits


@pytest.fixture
def clock(app, monkeypatch):
    """Включает ограничения, которые в остальных тестах выключены, и даёт часы, которые можно перевести."""
    now = SimpleNamespace(value=1000.0)
    monkeypatch.setattr(limits, "_hits", defaultdict(deque))
    monkeypatch.setattr(limits, "time", SimpleNamespace(monotonic=lambda: now.value))
    app.config["TESTING"] = False
    return now


def guess(visitor, address):
    data = {"password": "wrong-password"}
    return visitor.post("/admin/login", data, environ_base={"REMOTE_ADDR": address}).status_code


@pytest.mark.parametrize(
    ("addresses", "stranger"),
    [
        (["203.0.113.7"] * 10, "203.0.113.8"),
        ([f"2001:db8:0:1::{n}" for n in range(1, 11)], "2001:db8:0:2::1"),
        (["::ffff:203.0.113.7"] * 10, "::ffff:203.0.113.8"),
    ],
    ids=["ipv4", "ipv6 network", "ipv4 inside ipv6"],
)
def test_guessing_stops_for_one_visitor_only(visitor, clock, addresses, stranger):
    assert {guess(visitor, address) for address in addresses} == {200}
    same = addresses[0].replace("::1", "::ffff:1") if addresses[0].startswith("2001") else addresses[0]
    assert guess(visitor, same) == 429
    assert guess(visitor, stranger) == 200


def test_old_attempts_are_forgotten(visitor, clock, monkeypatch):
    monkeypatch.setattr(limits, "MANY", 3)
    for n in range(4):
        guess(visitor, f"203.0.113.{n}")
    clock.value += 901
    assert guess(visitor, "203.0.113.99") == 200
    assert len(limits._hits) == 1
