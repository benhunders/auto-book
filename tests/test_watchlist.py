from __future__ import annotations

import json

from sportcity_bot.watchlist import WatchList


def test_add_normalises_and_rejects_duplicates(tmp_path):
    wl = WatchList(tmp_path / "wl.json")

    assert wl.add("  BodyPump ") is True
    assert wl.add("bodypump") is False
    assert wl.add("   ") is False
    assert wl.names == ["bodypump"]


def test_remove(tmp_path):
    wl = WatchList(tmp_path / "wl.json")
    wl.add("Zumba")

    assert wl.remove("ZUMBA") is True
    assert wl.remove("zumba") is False
    assert wl.is_empty


def test_matches_is_case_insensitive_substring(tmp_path):
    wl = WatchList(tmp_path / "wl.json")
    wl.add("pump")

    assert wl.matches("BodyPump")
    assert wl.matches("BODYPUMP Express")
    assert not wl.matches("Zumba")


def test_empty_watchlist_matches_nothing(tmp_path):
    wl = WatchList(tmp_path / "wl.json")
    assert not wl.matches("BodyPump")
    assert not wl.matches("")


def test_persists_and_reloads(tmp_path):
    path = tmp_path / "wl.json"
    WatchList(path).add("Yoga")
    WatchList(path).add("BodyPump")

    assert json.loads(path.read_text()) == ["bodypump", "yoga"]
    assert WatchList(path).names == ["bodypump", "yoga"]


def test_load_skips_non_strings(tmp_path):
    path = tmp_path / "wl.json"
    path.write_text(json.dumps(["Yoga", 3, None, " Zumba "]))

    assert WatchList(path).names == ["yoga", "zumba"]


def test_corrupt_file_starts_empty(tmp_path):
    path = tmp_path / "wl.json"
    path.write_text("{oops")

    assert WatchList(path).is_empty
