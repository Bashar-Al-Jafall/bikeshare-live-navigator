"""Read the live GBFS feed of Metro Bike Share (Los Angeles).

GBFS (General Bikeshare Feed Specification) splits the data into several
JSON files. Two of them are needed here:

- station_information: static data (name, position, capacity)
- station_status: live data (available bikes and free docks)

Both files list stations by ``station_id``. This module downloads them and
joins them into one list of ``Station`` objects.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import requests

GBFS_URL = "https://gbfs.bcycle.com/bcycle_lametro/gbfs.json"
TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class Station:
    """One bike station with its static and live data."""

    station_id: str
    name: str
    lat: float
    lon: float
    capacity: int
    bikes_available: int
    docks_available: int
    is_renting: bool
    is_returning: bool
    address: str = ""
    electric_bikes: int = 0  # part of bikes_available
    last_reported: int = 0  # Unix time of the last status update

    @property
    def classic_bikes(self) -> int:
        return self.bikes_available - self.electric_bikes


def fetch_json(url: str, timeout: float = TIMEOUT_SECONDS) -> dict:
    """Download a JSON document and raise an error on HTTP failures."""
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.json()


def get_feed_urls(gbfs_index: dict, language: str = "en") -> dict[str, str]:
    """Map feed names (e.g. 'station_status') to their URLs.

    The index file gbfs.json lists all feeds per language, so the URLs
    are read from there instead of being hard-coded.
    """
    feeds = gbfs_index["data"][language]["feeds"]
    return {feed["name"]: feed["url"] for feed in feeds}


def parse_stations(information: dict, status: dict) -> list[Station]:
    """Join station_information and station_status by station_id.

    Stations are skipped if they have no live status or are not installed,
    because they cannot be used for renting or returning a bike.
    The Metro feed sends flags as 1/0 instead of true/false; bool() handles both.
    """
    status_by_id = {s["station_id"]: s for s in status["data"]["stations"]}

    stations = []
    for info in information["data"]["stations"]:
        live = status_by_id.get(info["station_id"])
        if live is None or not live.get("is_installed", True):
            continue

        bikes = int(live.get("num_bikes_available", 0))
        docks = int(live.get("num_docks_available", 0))
        bike_types = live.get("num_bikes_available_types") or {}
        # The Metro feed has no "capacity"; bikes + free docks is a good substitute.
        capacity = info.get("capacity")

        stations.append(
            Station(
                station_id=info["station_id"],
                name=info["name"],
                lat=float(info["lat"]),
                lon=float(info["lon"]),
                capacity=int(capacity) if capacity is not None else bikes + docks,
                bikes_available=bikes,
                docks_available=docks,
                is_renting=bool(live.get("is_renting", True)),
                is_returning=bool(live.get("is_returning", True)),
                address=info.get("address", ""),
                electric_bikes=int(bike_types.get("electric", 0)),
                last_reported=int(live.get("last_reported", 0)),
            )
        )
    return stations


def load_stations_from_dir(directory: str | Path) -> list[Station]:
    """Read a saved feed (see scripts/save_sample_feed.py) without internet."""
    directory = Path(directory)
    information = json.loads((directory / "station_information.json").read_text(encoding="utf-8"))
    status = json.loads((directory / "station_status.json").read_text(encoding="utf-8"))
    return parse_stations(information, status)


def load_live_stations(gbfs_url: str = GBFS_URL) -> list[Station]:
    """Download the current feed and return all usable stations."""
    urls = get_feed_urls(fetch_json(gbfs_url))
    information = fetch_json(urls["station_information"])
    status = fetch_json(urls["station_status"])
    return parse_stations(information, status)
