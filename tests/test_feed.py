"""Tests for feed.py. They use small synthetic files in GBFS format,
so they run without internet access."""

import json
from pathlib import Path

import pytest

from bikeshare_navigator.feed import get_feed_urls, parse_stations

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def stations():
    return parse_stations(load("station_information.json"), load("station_status.json"))


def test_joins_static_and_live_data(stations):
    flower = next(s for s in stations if s.station_id == "test_001")
    assert flower.name == "7th & Flower"
    assert flower.capacity == 20
    assert flower.bikes_available == 5
    assert flower.docks_available == 15


def test_skips_station_that_is_not_installed(stations):
    assert "test_004" not in {s.station_id for s in stations}


def test_skips_station_without_live_status(stations):
    assert "test_005" not in {s.station_id for s in stations}


def test_keeps_stations_with_zero_bikes_or_docks(stations):
    # Filtering by bikes or docks belongs to the search step, not to parsing.
    ids = {s.station_id for s in stations}
    assert {"test_002", "test_003"} <= ids


def test_reads_returning_flag(stations):
    grand_park = next(s for s in stations if s.station_id == "test_003")
    assert grand_park.is_returning is False


def test_get_feed_urls_maps_names_to_urls():
    index = {
        "data": {
            "en": {
                "feeds": [
                    {"name": "station_information", "url": "https://example.org/info.json"},
                    {"name": "station_status", "url": "https://example.org/status.json"},
                ]
            }
        }
    }
    urls = get_feed_urls(index)
    assert urls["station_status"] == "https://example.org/status.json"
    assert len(urls) == 2


def test_capacity_falls_back_to_bikes_plus_docks(stations):
    # The real Metro feed has no "capacity" field.
    flower = next(s for s in stations if s.station_id == "test_001")
    assert flower.capacity == 5 + 15


def test_capacity_from_feed_is_used_if_present(stations):
    pershing = next(s for s in stations if s.station_id == "test_006")
    assert pershing.capacity == 12


def test_reads_bike_types_and_address(stations):
    flower = next(s for s in stations if s.station_id == "test_001")
    assert flower.electric_bikes == 2
    assert flower.classic_bikes == 3
    assert flower.address == "700 Flower St"
    assert flower.last_reported == 1796983776


def test_flags_given_as_1_and_0_become_booleans(stations):
    flower = next(s for s in stations if s.station_id == "test_001")
    assert flower.is_renting is True and flower.is_returning is True
