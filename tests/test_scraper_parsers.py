"""Offline tests for the scraper's pure parsing helpers (no browser, no HTTP)."""

from __future__ import annotations

import pytest

from sportcity_bot.scraper import (
    _extract_club_slug,
    _parse_dom_schedule,
    _parse_perfectgym_classes,
)


def _by_name(lessons):
    return {l.name: l for l in lessons}


# ---------------------------------------------------------------------------
# _extract_club_slug
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://www.sportcity.nl/utrecht/leidsche-rijn-sportpark/groepslesrooster",
            "leidsche-rijn-sportpark",
        ),
        (
            "https://www.sportcity.nl/utrecht/leidsche-rijn-sportpark/groepslesrooster/",
            "leidsche-rijn-sportpark",
        ),
        ("https://example.invalid/city/some-club/other-page", "some-club"),
        ("", ""),
    ],
)
def test_extract_club_slug(url, expected):
    assert _extract_club_slug(url) == expected


# ---------------------------------------------------------------------------
# _parse_dom_schedule (Playwright fallback)
# ---------------------------------------------------------------------------


def test_dom_parser_dedupes_container_elements(frozen_now, dom_extraction):
    lessons = _parse_dom_schedule(dom_extraction)
    # 6 raw matches, one of which is a parent container repeating BodyPump.
    assert [l.name for l in lessons] == [
        "Yoga",
        "BodyPump",
        "Zumba",
        "SuperCycle",
        "HIIT",
    ]


def test_dom_parser_assigns_dates_by_vertical_position(frozen_now, dom_extraction):
    lessons = _by_name(_parse_dom_schedule(dom_extraction))
    assert lessons["BodyPump"].date == "2026-12-07"
    assert lessons["Zumba"].date == "2026-12-07"
    assert lessons["SuperCycle"].date == "2026-12-08"
    assert lessons["HIIT"].date == "2026-12-08"
    # Above the first header -> falls back to "today".
    assert lessons["Yoga"].date == "2026-12-07"


def test_dom_parser_splits_instructor_and_location(frozen_now, dom_extraction):
    lessons = _by_name(_parse_dom_schedule(dom_extraction))

    assert (lessons["BodyPump"].instructor, lessons["BodyPump"].location) == (
        "Conny",
        "Zaal 1",
    )
    assert (lessons["Zumba"].instructor, lessons["Zumba"].location) == (
        "Marian",
        "Studio 2",
    )
    assert (lessons["SuperCycle"].instructor, lessons["SuperCycle"].location) == (
        "Kees",
        "SuperCycle Zaal",
    )
    # No recognised location keyword -> whole remainder is the instructor.
    assert (lessons["Yoga"].instructor, lessons["Yoga"].location) == ("Anna", "")
    # No detail line at all.
    assert (lessons["HIIT"].instructor, lessons["HIIT"].location) == ("", "")


def test_dom_parser_keeps_times_and_marks_bookable(frozen_now, dom_extraction):
    bodypump = _by_name(_parse_dom_schedule(dom_extraction))["BodyPump"]
    assert (bodypump.time_start, bodypump.time_end) == ("08:00", "09:00")
    assert bodypump.bookable is True
    assert bodypump.spots_available is None


def test_dom_parser_rolls_january_headers_into_next_year(frozen_now):
    raw = {
        "dateHeaders": [
            {"text": "woensdag 30 december", "day": 30, "month": "december", "y": 0},
            {"text": "vrijdag 1 januari", "day": 1, "month": "januari", "y": 300},
        ],
        "results": [
            {"timeStart": "10:00", "timeEnd": "11:00", "afterTime": "Pilates", "y": 50},
            {
                "timeStart": "10:00",
                "timeEnd": "11:00",
                "afterTime": "Spinning",
                "y": 350,
            },
        ],
    }
    lessons = _by_name(_parse_dom_schedule(raw))
    assert lessons["Pilates"].date == "2026-12-30"
    assert lessons["Spinning"].date == "2027-01-01"


def test_dom_parser_ignores_unknown_month_headers(frozen_now):
    raw = {
        "dateHeaders": [{"text": "7 smarch", "day": 7, "month": "smarch", "y": 0}],
        "results": [
            {"timeStart": "10:00", "timeEnd": "11:00", "afterTime": "Yoga", "y": 50}
        ],
    }
    [lesson] = _parse_dom_schedule(raw)
    assert lesson.date == "2026-12-07"


def test_dom_parser_handles_empty_extraction(frozen_now):
    assert _parse_dom_schedule({}) == []


# ---------------------------------------------------------------------------
# _parse_perfectgym_classes (API strategies)
# ---------------------------------------------------------------------------


def test_perfectgym_parser_skips_non_dicts_and_dedupes(frozen_now, perfectgym_classes):
    lessons = _parse_perfectgym_classes(perfectgym_classes)
    assert [l.name for l in lessons] == [
        "BodyPump",
        "Zumba",
        "Yoga",
        "Mystery",
        "Broken",
    ]


def test_perfectgym_parser_full_class_is_not_bookable(frozen_now, perfectgym_classes):
    bodypump = _by_name(_parse_perfectgym_classes(perfectgym_classes))["BodyPump"]
    assert bodypump.date == "2026-12-10"
    assert (bodypump.time_start, bodypump.time_end) == ("18:00", "18:55")
    assert (bodypump.instructor, bodypump.location) == ("Conny", "Zaal 1")
    assert (bodypump.spots_available, bodypump.spots_total) == (0, 20)
    assert bodypump.bookable is False


def test_perfectgym_parser_alternate_keys_and_open_spots(
    frozen_now, perfectgym_classes
):
    zumba = _by_name(_parse_perfectgym_classes(perfectgym_classes))["Zumba"]
    assert zumba.date == "2026-12-11"
    assert (zumba.time_start, zumba.time_end) == ("09:00", "09:45")
    assert (zumba.instructor, zumba.location) == ("Marian", "Studio 2")
    assert (zumba.spots_available, zumba.spots_total) == (12, 15)
    assert zumba.bookable is True


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known bug: `cls.get('isBookable') or cls.get('bookable')` turns an explicit "
        "False into None, so the capacity-based value wins. Remove this marker once fixed."
    ),
)
def test_perfectgym_parser_explicit_is_bookable_wins(frozen_now, perfectgym_classes):
    yoga = _by_name(_parse_perfectgym_classes(perfectgym_classes))["Yoga"]
    assert yoga.spots_available == 8
    assert yoga.bookable is False


def test_perfectgym_parser_missing_dates_use_placeholders(
    frozen_now, perfectgym_classes
):
    mystery = _by_name(_parse_perfectgym_classes(perfectgym_classes))["Mystery"]
    assert mystery.date == "2026-12-07"
    assert (mystery.time_start, mystery.time_end) == ("??:??", "??:??")
    assert mystery.spots_total is None
    assert mystery.bookable is False


def test_perfectgym_parser_tolerates_garbage_values(frozen_now, perfectgym_classes):
    broken = _by_name(_parse_perfectgym_classes(perfectgym_classes))["Broken"]
    assert broken.date == "not-a-date"
    assert broken.time_start == "??:??"
    assert broken.spots_total is None
    assert broken.spots_available is None
