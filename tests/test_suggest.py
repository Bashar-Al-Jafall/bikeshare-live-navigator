"""Tests for suggest.py. A fake HTTP session replaces the autocomplete API."""

from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from bikeshare_navigator.feed import load_stations_from_dir
from bikeshare_navigator.suggest import (
    AUTOCOMPLETE_URL,
    Place,
    PlaceAutocomplete,
    make_autocomplete,
    resolve_place,
    station_suggestions,
    suggest,
)

FIXTURES = Path(__file__).parent / "fixtures"

PELIAS_ANSWER = {
    "features": [
        {"properties": {"label": "Crypto.com Arena, Los Angeles, CA, USA"},
         "geometry": {"coordinates": [-118.2673, 34.0430]}},
        {"properties": {"label": "Union Station, Los Angeles, CA, USA"},
         "geometry": {"coordinates": [-118.2365, 34.0562]}},
    ]
}


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status = data, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"status {self.status}")

    def json(self):
        return self.data


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response, self.error = response, error
        self.calls = []

    def get(self, url, params, headers, timeout):
        self.calls.append({"url": url, "params": params, "headers": headers})
        if self.error:
            raise self.error
        return self.response


@pytest.fixture
def stations():
    return load_stations_from_dir(FIXTURES)


# --- stations ----------------------------------------------------------------

def test_station_match_ignores_case(stations):
    assert [p.label for p in station_suggestions(stations, "FLOWER")] == ["7th & Flower (bike station)"]


def test_station_match_uses_address_and_all_words(stations):
    # "Grand Ave" only appears in the address of Grand Park.
    assert [p.label for p in station_suggestions(stations, "200 grand")] == ["Grand Park (bike station)"]
    assert station_suggestions(stations, "grand flower") == []


def test_station_suggestion_has_coordinates(stations):
    place = station_suggestions(stations, "union")[0]
    assert place.point == (34.05661, -118.23721)


# --- autocomplete API ----------------------------------------------------------

def test_autocomplete_request_is_limited_to_los_angeles():
    session = FakeSession(FakeResponse(PELIAS_ANSWER))
    PlaceAutocomplete("my-key", session)("crypto")

    call = session.calls[0]
    assert call["url"] == AUTOCOMPLETE_URL
    assert call["params"]["text"] == "crypto"
    assert call["params"]["boundary.rect.min_lat"] < 34.05 < call["params"]["boundary.rect.max_lat"]
    assert call["headers"]["Authorization"] == "my-key"


def test_autocomplete_answer_becomes_places_in_lat_lon_order():
    places = PlaceAutocomplete("k", FakeSession(FakeResponse(PELIAS_ANSWER)))("crypto")
    assert places[0] == Place("Crypto.com Arena, Los Angeles, CA", 34.0430, -118.2673)


def test_autocomplete_skips_short_text_without_calling_the_api():
    session = FakeSession(FakeResponse(PELIAS_ANSWER))
    assert PlaceAutocomplete("k", session)("cr") == []
    assert session.calls == []


@pytest.mark.parametrize("session", [
    FakeSession(error=requests.ConnectionError("offline")),
    FakeSession(FakeResponse({}, status=403)),
    FakeSession(FakeResponse({"unexpected": True})),
])
def test_autocomplete_problems_give_no_suggestions_instead_of_an_error(session):
    assert PlaceAutocomplete("k", session)("crypto") == []


def test_make_autocomplete_needs_a_key():
    assert make_autocomplete(api_key="") is None
    assert isinstance(make_autocomplete(api_key="abc"), PlaceAutocomplete)


# --- combining -----------------------------------------------------------------

def test_suggest_puts_places_before_stations(stations):
    places = [Place("Union Station, Los Angeles, CA", 34.0562, -118.2365)]
    labels = [p.label for p in suggest("union", stations, places)]
    assert labels == ["Union Station, Los Angeles, CA", "Union Station (bike station)"]


def test_suggest_offers_typed_text_when_the_api_has_nothing(stations):
    labels = [p.label for p in suggest("Union", stations, places=[])]
    assert labels[-1] == "Union"


def test_suggest_coordinates_only(stations):
    assert suggest("34.05, -118.25", stations, places=[]) == [Place("34.05000, -118.25000", 34.05, -118.25)]


def test_suggest_empty_text(stations):
    assert suggest("   ", stations, places=[]) == []


# --- resolving -----------------------------------------------------------------

class FakeGeocoder:
    def __init__(self):
        self.queries = []

    def geocode(self, query, **kwargs):
        self.queries.append(query)
        return SimpleNamespace(latitude=34.0, longitude=-118.0)


def test_place_with_coordinates_needs_no_geocoding():
    geocoder = FakeGeocoder()
    assert resolve_place(Place("Somewhere", 34.1, -118.2), geocoder) == ("Somewhere", (34.1, -118.2))
    assert geocoder.queries == []


@pytest.mark.parametrize("value", [Place("Grand Park, Los Angeles"), "Grand Park, Los Angeles"])
def test_typed_text_is_geocoded_once(value):
    geocoder = FakeGeocoder()
    assert resolve_place(value, geocoder) == ("Grand Park, Los Angeles", (34.0, -118.0))
    assert geocoder.queries == ["Grand Park, Los Angeles"]
