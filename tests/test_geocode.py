"""Tests for geocode.py. A fake geocoder replaces Nominatim, so no internet is needed."""

from types import SimpleNamespace

import pytest

from bikeshare_navigator.geocode import LocationNotFoundError, geocode, parse_coordinates


class FakeGeocoder:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def geocode(self, query, **kwargs):
        self.calls.append((query, kwargs))
        return self.result


class FailingGeocoder:
    def geocode(self, query, **kwargs):
        raise AssertionError("the geocoder must not be called for coordinates")


@pytest.mark.parametrize("text, expected", [
    ("34.04855,-118.25905", (34.04855, -118.25905)),
    (" 34.04855 , -118.25905 ", (34.04855, -118.25905)),
])
def test_parse_valid_coordinates(text, expected):
    assert parse_coordinates(text) == expected


@pytest.mark.parametrize("text", [
    "Union Station, Los Angeles",  # address with a comma
    "34.05",                        # only one number
    "95.0, -118.2",                 # latitude out of range
    "34.0, -200.0",                 # longitude out of range
])
def test_parse_rejects_non_coordinates(text):
    assert parse_coordinates(text) is None


def test_coordinates_skip_the_geocoder():
    assert geocode("34.0,-118.2", geocoder=FailingGeocoder()) == (34.0, -118.2)


def test_address_is_looked_up_inside_los_angeles():
    fake = FakeGeocoder(SimpleNamespace(latitude=34.0566, longitude=-118.2372))
    assert geocode("Union Station, Los Angeles", geocoder=fake) == (34.0566, -118.2372)

    query, options = fake.calls[0]
    assert query == "Union Station, Los Angeles"
    assert options["bounded"] is True


def test_unknown_address_raises_error():
    with pytest.raises(LocationNotFoundError):
        geocode("Nowhere Street 99999", geocoder=FakeGeocoder(None))
