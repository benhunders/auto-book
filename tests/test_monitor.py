"""Notification / dedupe logic of ``LessonMonitor.check_once``.

Scraping and Telegram sending are replaced with in-memory fakes, so these tests
never touch SportCity, PerfectGym or Telegram.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from sportcity_bot import monitor as monitor_mod
from sportcity_bot.config import Settings
from sportcity_bot.models import Lesson
from sportcity_bot.watchlist import WatchList


def _lesson(name: str, date: str = "2026-12-10", start: str = "18:00") -> Lesson:
    return Lesson(
        name=name, date=date, time_start=start, time_end="19:00", bookable=True
    )


BODYPUMP = _lesson("BodyPump")
ZUMBA = _lesson("Zumba", start="09:00")
BODYPUMP_NEXT_WEEK = _lesson("BodyPump", date="2026-12-17")


class FakeSchedule:
    """Stands in for ``scrape_schedule``; returns queued results in order."""

    def __init__(self) -> None:
        self.results: list = []
        self.calls = 0

    async def __call__(self, url, **kwargs):
        self.calls += 1
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture
def seen_file(tmp_path, monkeypatch):
    path = tmp_path / "seen_lessons.json"
    monkeypatch.setattr(monitor_mod, "SEEN_FILE", path)
    return path


@pytest.fixture
def schedule(monkeypatch):
    fake = FakeSchedule()
    monkeypatch.setattr(monitor_mod, "scrape_schedule", fake)
    return fake


@pytest.fixture
def sent(monkeypatch):
    """Records every lesson the monitor tries to notify about."""
    calls: list[tuple[str, Lesson]] = []

    async def fake_send(app, chat_id, lesson):
        calls.append((chat_id, lesson))

    monkeypatch.setattr(monitor_mod, "send_lesson_notification", fake_send)
    return calls


@pytest.fixture
def watchlist(tmp_path):
    wl = WatchList(tmp_path / "watchlist.json")
    wl.add("bodypump")
    return wl


@pytest.fixture
def settings():
    return Settings(_env_file=None, telegram_bot_token="fake", telegram_chat_id="42")


def _make_monitor(settings, watchlist):
    app = SimpleNamespace(bot_data={})
    return monitor_mod.LessonMonitor(app, settings, watchlist)


async def test_notifies_only_watched_lessons(
    seen_file, schedule, sent, watchlist, settings
):
    schedule.results = [[BODYPUMP, ZUMBA]]
    mon = _make_monitor(settings, watchlist)

    matching = await mon.check_once()

    assert matching == [BODYPUMP]
    assert sent == [("42", BODYPUMP)]
    assert mon.app.bot_data["lessons_found"] == 2
    assert mon.app.bot_data["known_lesson_names"] == {"BodyPump", "Zumba"}
    assert mon.app.bot_data["notified_count"] == 1


async def test_does_not_renotify_same_lesson(
    seen_file, schedule, sent, watchlist, settings
):
    schedule.results = [[BODYPUMP, ZUMBA], [BODYPUMP, ZUMBA]]
    mon = _make_monitor(settings, watchlist)

    await mon.check_once()
    second = await mon.check_once()

    assert second == []
    assert len(sent) == 1


async def test_new_occurrence_of_watched_lesson_is_notified(
    seen_file, schedule, sent, watchlist, settings
):
    schedule.results = [[BODYPUMP], [BODYPUMP, BODYPUMP_NEXT_WEEK]]
    mon = _make_monitor(settings, watchlist)

    await mon.check_once()
    second = await mon.check_once()

    assert second == [BODYPUMP_NEXT_WEEK]
    assert [lesson for _, lesson in sent] == [BODYPUMP, BODYPUMP_NEXT_WEEK]


async def test_empty_watchlist_sends_nothing(
    seen_file, schedule, sent, settings, tmp_path
):
    schedule.results = [[BODYPUMP, ZUMBA]]
    mon = _make_monitor(settings, WatchList(tmp_path / "empty.json"))

    assert await mon.check_once() == []
    assert sent == []


async def test_empty_scrape_keeps_state_and_does_not_renotify(
    seen_file, schedule, sent, watchlist, settings
):
    """Regression test for 0794633: a silent scrape failure must not reset state."""
    schedule.results = [[BODYPUMP], [], [BODYPUMP]]
    mon = _make_monitor(settings, watchlist)

    await mon.check_once()
    saved_before = json.loads(seen_file.read_text())
    assert await mon.check_once() == []
    assert json.loads(seen_file.read_text()) == saved_before
    assert await mon.check_once() == []

    assert len(sent) == 1


async def test_scrape_exception_keeps_state(
    seen_file, schedule, sent, watchlist, settings
):
    schedule.results = [[BODYPUMP], RuntimeError("boom"), [BODYPUMP]]
    mon = _make_monitor(settings, watchlist)

    await mon.check_once()
    assert await mon.check_once() == []
    assert await mon.check_once() == []

    assert len(sent) == 1


async def test_lessons_that_drop_off_are_forgotten(
    seen_file, schedule, sent, watchlist, settings
):
    schedule.results = [[BODYPUMP, ZUMBA], [ZUMBA]]
    mon = _make_monitor(settings, watchlist)

    await mon.check_once()
    await mon.check_once()

    saved = json.loads(seen_file.read_text())
    assert saved["seen"] == [ZUMBA.uid]
    assert saved["notified"] == []


async def test_state_survives_restart(seen_file, schedule, sent, watchlist, settings):
    schedule.results = [[BODYPUMP, ZUMBA], [BODYPUMP, ZUMBA]]

    await _make_monitor(settings, watchlist).check_once()
    restarted = _make_monitor(settings, watchlist)

    assert await restarted.check_once() == []
    assert len(sent) == 1


async def test_corrupt_seen_file_is_ignored(
    seen_file, schedule, sent, watchlist, settings
):
    seen_file.write_text("{not json")
    schedule.results = [[BODYPUMP]]
    mon = _make_monitor(settings, watchlist)

    assert await mon.check_once() == [BODYPUMP]


async def test_failed_send_is_not_counted(
    seen_file, schedule, watchlist, settings, monkeypatch
):
    async def failing_send(app, chat_id, lesson):
        raise RuntimeError("telegram down")

    monkeypatch.setattr(monitor_mod, "send_lesson_notification", failing_send)
    schedule.results = [[BODYPUMP]]
    mon = _make_monitor(settings, watchlist)

    await mon.check_once()

    assert mon.app.bot_data["notified_count"] == 0
    assert json.loads(seen_file.read_text())["notified"] == []
