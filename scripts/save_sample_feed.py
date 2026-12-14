"""Download the live feed once and save it as test data.

Run from the project root:
    python -m scripts.save_sample_feed

The files are written to tests/fixtures/live/ so that tests and
experiments can run later without internet access.
"""

import json
from pathlib import Path

from bikeshare_navigator.feed import GBFS_URL, fetch_json, get_feed_urls, parse_stations

OUTPUT_DIR = Path("tests/fixtures/live")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    index = fetch_json(GBFS_URL)
    urls = get_feed_urls(index)

    documents = {"gbfs": index}
    for name in ("station_information", "station_status"):
        documents[name] = fetch_json(urls[name])

    for name, document in documents.items():
        path = OUTPUT_DIR / f"{name}.json"
        path.write_text(json.dumps(document, indent=2), encoding="utf-8")
        print(f"saved {path}")

    stations = parse_stations(documents["station_information"], documents["station_status"])
    bikes = sum(s.bikes_available for s in stations)
    docks = sum(s.docks_available for s in stations)
    print(f"{len(stations)} usable stations, {bikes} bikes available, {docks} free docks")


if __name__ == "__main__":
    main()
