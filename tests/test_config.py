from __future__ import annotations

import pytest
from pydantic import ValidationError

from sportcity_bot.config import Settings


def test_defaults(monkeypatch):
    for var in ("SPORTCITY_SCHEDULE_URL", "POLL_INTERVAL_SECONDS", "WEEKS_AHEAD"):
        monkeypatch.delenv(var, raising=False)

    s = Settings(_env_file=None, telegram_bot_token="t", telegram_chat_id="1")

    assert s.poll_interval_seconds == 300
    assert s.weeks_ahead == 3
    assert s.sportcity_schedule_url.endswith(
        "/leidsche-rijn-sportpark/groepslesrooster"
    )


def test_reads_and_coerces_env_vars(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "env-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")
    monkeypatch.setenv("POLL_INTERVAL_SECONDS", "60")
    monkeypatch.setenv("WEEKS_AHEAD", "1")
    monkeypatch.setenv(
        "SPORTCITY_SCHEDULE_URL", "https://example.invalid/x/club/groepslesrooster"
    )

    s = Settings(_env_file=None)

    assert s.telegram_bot_token == "env-token"
    assert s.telegram_chat_id == "12345"
    assert s.poll_interval_seconds == 60
    assert s.weeks_ahead == 1
    assert s.sportcity_schedule_url == "https://example.invalid/x/club/groepslesrooster"


def test_reads_env_file(tmp_path, monkeypatch):
    for var in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "POLL_INTERVAL_SECONDS"):
        monkeypatch.delenv(var, raising=False)
    env_file = tmp_path / "test.env"
    env_file.write_text(
        "TELEGRAM_BOT_TOKEN=file-token\nTELEGRAM_CHAT_ID=7\nPOLL_INTERVAL_SECONDS=120\n"
    )

    s = Settings(_env_file=env_file)

    assert (s.telegram_bot_token, s.telegram_chat_id) == ("file-token", "7")
    assert s.poll_interval_seconds == 120


def test_missing_required_values_raise(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_integer_raises(monkeypatch):
    monkeypatch.setenv("POLL_INTERVAL_SECONDS", "five minutes")

    with pytest.raises(ValidationError):
        Settings(_env_file=None, telegram_bot_token="t", telegram_chat_id="1")
