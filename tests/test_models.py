from __future__ import annotations

import pytest

from sportcity_bot.models import Lesson


def test_uid_is_stable_and_ignores_non_identity_fields():
    a = Lesson(name="BodyPump", date="2026-12-10", time_start="18:00", time_end="18:55")
    b = Lesson(
        name="BodyPump",
        date="2026-12-10",
        time_start="18:00",
        time_end="19:00",
        instructor="Conny",
        spots_available=3,
        spots_total=20,
        bookable=True,
    )
    assert a.uid == b.uid
    assert len(a.uid) == 12


@pytest.mark.parametrize(
    ("name", "date", "start"),
    [
        ("BodyPump", "2026-12-11", "18:00"),
        ("BodyPump", "2026-12-10", "19:00"),
        ("Zumba", "2026-12-10", "18:00"),
    ],
)
def test_uid_differs_by_date_time_or_name(name, date, start):
    base = Lesson(name="BodyPump", date="2026-12-10", time_start="18:00", time_end="")
    other = Lesson(name=name, date=date, time_start=start, time_end="")
    assert base.uid != other.uid


def test_display_with_spot_counts():
    lesson = Lesson(
        name="BodyPump",
        date="2026-12-10",
        time_start="18:00",
        time_end="18:55",
        instructor="Conny",
        location="Zaal 1",
        spots_available=3,
        spots_total=20,
    )
    assert lesson.display == (
        "📋 *BodyPump*\n📅 2026-12-10  🕐 18:00–18:55\n👤 - Conny @ Zaal 1 (3/20 spots)"
    )


def test_display_bookable_without_counts():
    lesson = Lesson(
        name="Yoga",
        date="2026-12-10",
        time_start="07:00",
        time_end="07:45",
        bookable=True,
    )
    assert lesson.display.endswith("👤 (spots available!)")


def test_display_minimal():
    lesson = Lesson(
        name="Yoga", date="2026-12-10", time_start="07:00", time_end="07:45"
    )
    assert lesson.display.endswith("👤")
