"""Pure keyboard/text builders and the notification payload (no Telegram calls)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from sportcity_bot.models import Lesson
from sportcity_bot.telegram_bot import (
    ADD,
    BOOK,
    LESSONS_PER_PAGE,
    MENU,
    MENU_ADD_PAGE,
    REFRESH,
    REMOVE,
    _add_lessons_keyboard,
    _main_menu_text,
    send_lesson_notification,
)
from sportcity_bot.watchlist import WatchList


@pytest.fixture
def wl(tmp_path):
    return WatchList(tmp_path / "wl.json")


def _callbacks(markup):
    return [[b.callback_data for b in row] for row in markup.inline_keyboard]


def test_picker_single_page_rows_of_two(wl):
    wl.add("pump")
    markup = _add_lessons_keyboard(["BodyPump", "Yoga", "Zumba"], wl)
    rows = markup.inline_keyboard

    assert [b.text for b in rows[0]] == ["✓ BodyPump", "Yoga"]
    assert _callbacks(markup) == [
        [f"{REMOVE}BodyPump", f"{ADD}Yoga"],
        [f"{ADD}Zumba"],
        [REFRESH, MENU],
    ]


def test_picker_paginates(wl):
    names = [f"Lesson {i:02d}" for i in range(LESSONS_PER_PAGE + 3)]

    first = _add_lessons_keyboard(names, wl, page=0).inline_keyboard
    nav = first[-2]
    assert [b.text for b in nav] == ["1/2", "Next ▶"]
    assert nav[-1].callback_data == f"{MENU_ADD_PAGE}1"

    last = _add_lessons_keyboard(names, wl, page=1).inline_keyboard
    lesson_buttons = [b.text for row in last[:-2] for b in row]
    assert lesson_buttons == names[LESSONS_PER_PAGE:]
    assert [b.text for b in last[-2]] == ["◀ Prev", "2/2"]


@pytest.mark.parametrize("page", [-5, 99])
def test_picker_clamps_out_of_range_pages(wl, page):
    names = [f"Lesson {i:02d}" for i in range(LESSONS_PER_PAGE * 2)]
    markup = _add_lessons_keyboard(names, wl, page=page)
    counter = [b.text for b in markup.inline_keyboard[-2] if "/" in b.text]
    assert counter == ["1/2" if page < 0 else "2/2"]


def test_picker_with_no_names_still_has_back_row(wl):
    assert _callbacks(_add_lessons_keyboard([], wl)) == [[REFRESH, MENU]]


def test_main_menu_text(wl):
    assert "Tap *Add lessons*" in _main_menu_text(wl)
    wl.add("Zumba")
    wl.add("BodyPump")
    assert "Watching: bodypump, zumba" in _main_menu_text(wl)


async def test_send_lesson_notification_payload():
    sent = []

    async def send_message(**kwargs):
        sent.append(kwargs)

    app = SimpleNamespace(bot=SimpleNamespace(send_message=send_message))
    lesson = Lesson(
        name="BodyPump", date="2026-12-10", time_start="18:00", time_end="18:55"
    )

    await send_lesson_notification(app, "42", lesson)

    [msg] = sent
    assert msg["chat_id"] == "42"
    assert msg["parse_mode"] == "Markdown"
    assert msg["text"].startswith("New lesson available!\n\n📋 *BodyPump*")
    [[button]] = msg["reply_markup"].inline_keyboard
    assert button.callback_data == f"{BOOK}{lesson.uid}"
