"""Shared test setup.

Everything here keeps the suite fully offline and away from real credentials:

- ``sportcity_bot.config`` builds a ``Settings()`` object at import time, which
  requires the Telegram variables. We force obviously fake values *before* any
  bot module is imported so a developer's real shell env is never picked up.
- Every test runs in its own temporary working directory, so the relative
  ``watchlist.json`` / ``seen_lessons.json`` paths never touch the checkout.
- Outbound socket connections are blocked; a test that accidentally reaches
  for the network fails loudly instead of contacting a real service.
"""

from __future__ import annotations

import json
import os
import socket
from datetime import datetime
from pathlib import Path

import pytest

os.environ["TELEGRAM_BOT_TOKEN"] = "000000:test-token-not-real"
os.environ["TELEGRAM_CHAT_ID"] = "0"
os.environ["SPORTCITY_EMAIL"] = ""
os.environ["SPORTCITY_PASSWORD"] = ""

FIXTURES = Path(__file__).parent / "fixtures"

# A fixed "now" used wherever parsers depend on the current date.
FROZEN_NOW = datetime(2026, 12, 7, 12, 0, 0)


class FrozenDatetime(datetime):
    """``datetime`` subclass whose ``now()`` always returns ``FROZEN_NOW``."""

    @classmethod
    def now(cls, tz=None):
        return cls.fromisoformat(FROZEN_NOW.isoformat())


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def guard(*args, **kwargs):
        raise RuntimeError("Network access is disabled in tests")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket.socket, "connect_ex", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


@pytest.fixture
def frozen_now(monkeypatch):
    """Freeze ``datetime.now()`` inside the scraper module."""
    from sportcity_bot import scraper

    monkeypatch.setattr(scraper, "datetime", FrozenDatetime)
    return FROZEN_NOW


def _load_json(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def dom_extraction() -> dict:
    """Saved output of ``EXTRACT_SCHEDULE_JS`` for one schedule week."""
    return _load_json("dom_extraction_week.json")


@pytest.fixture
def perfectgym_classes() -> list:
    """Saved PerfectGym class-calendar payload (mixed shapes and bad rows)."""
    return _load_json("perfectgym_classes.json")
