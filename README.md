# Bike-Share Live Navigator

Find a Metro Bike Share bike, a free dock or the fastest way across Los Angeles on foot and by bike, based on live station data.

![Planned trip from Union Station to Crypto.com Arena](docs/route.png)

*Union Station to Crypto.com Arena: 21 min by bike instead of 48 min on foot (street routes from openrouteservice, live data from 14 Dec 2026).*

## What it does

- **Find a bike:** the K nearest stations that have a bike (or an e-bike) available right now.
- **Find a dock:** the K nearest stations where you can return a bike right now.
- **Plan a route:** the fastest trip from A to B using only walking and Metro bikes (walk to a station, ride, walk to the goal), compared with walking the whole way.
- **Live map:** all stations of the network, colored by how many bikes or free docks they have.
- **Suggestions while typing** for addresses, places and station names.

Everything is available as a Streamlit web app and as a command-line tool.

| Find a bike (e-bikes only) | Live overview |
|---|---|
| ![Nearest stations with e-bikes in Venice](docs/find-a-bike.png) | ![All stations colored by available bikes](docs/overview.png) |

## Quick start

Requires Python 3.10 or newer (tested with Python 3.13 on Windows).

```bash
git clone https://github.com/Bashar-Al-Jafall/bikeshare-live-navigator.git
cd bikeshare-live-navigator
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Street routes and address suggestions use [openrouteservice](https://openrouteservice.org). Create a free API key there, copy `.env.example` to `.env` and add the key:

```
ORS_API_KEY=your-key
```

Without a key the app still works and estimates times from straight-line distances.

**Web app**

```bash
streamlit run app.py
```

**Command line**

```bash
python main.py bikes --at "Union Station, Los Angeles" -k 5 --ebike
python main.py docks --at "34.04855,-118.25905" --map docks.html
python main.py route --start "Union Station, Los Angeles" --goal "Crypto.com Arena, Los Angeles" --map route.html
```

```
Recommendation: bike (21 min instead of 48 min on foot)
  1. foot   0.2 km    2 min  to Union Station West Portal (24 bikes)
  2. bike   3.8 km   14 min  to Figueroa & 11th (3 free docks)
  3. foot   0.2 km    3 min  to your goal
  + 2 min for unlocking and docking
Routing: openrouteservice
```

`python -m scripts.save_sample_feed` saves the current live feed to `tests/fixtures/live/`; add `--feed-dir tests/fixtures/live` to any command to work offline with that copy.

## How it works

1. **Live data.** The station list and the live status (bikes by type, free docks, renting/returning) come from the public [GBFS](https://gbfs.org) feed of Metro Bike Share and are joined by `station_id`.
2. **Nearest stations.** Distances are great-circle distances (haversine formula). `heapq.nsmallest` keeps only the K best candidates instead of sorting all stations.
3. **Route planning.** The planner takes the K nearest stations with bikes around the start and the K nearest stations with free docks around the goal, rates all K × K pairs with a fast offline estimate, and routes only the best pair with openrouteservice. A trip therefore needs **4 API calls, whatever K is**, which keeps the app within the free daily quota. The bike trip is recommended only if it is faster than walking.
4. **Fallback.** If the routing service is unavailable (no key, no internet, quota used up), the app falls back to the offline estimate and says so.
5. **Addresses.** Suggestions while typing come from the openrouteservice autocomplete (limited to the Los Angeles area) and from station names. Free text is looked up once on submit with Nominatim (OpenStreetMap), which does not allow search-as-you-type.

## Project structure

```
bikeshare_navigator/
  feed.py       live GBFS feed -> Station objects
  search.py     haversine distance, K nearest stations
  geocode.py    coordinates or address -> position (Nominatim)
  routing.py    walking and cycling legs (openrouteservice, offline fallback)
  planner.py    best station pair, bike vs. walking
  suggest.py    suggestions while typing
  mapview.py    maps with folium
  views.py      HTML parts of the app (trip line diagram, dock rack)
  design.py     colors and formatting
app.py          Streamlit web app
main.py         command-line interface
tests/          95 pytest tests with sample GBFS files, no internet needed
```

## Tests

```bash
pytest
```

All tests run offline in about a second. External services are replaced by small fakes (HTTP session, geocoder, router), so the tests also check things like the (lon, lat) order expected by openrouteservice, the fallback on network errors and that a trip uses only four routing calls.

## Assumptions and limitations

- The offline estimate stretches the straight-line distance by 1.3 and assumes 5 km/h on foot, 15 km/h by bike and 20 km/h by e-bike. On the example trip it was 2 minutes off the real street route (23 vs. 21 min).
- Every bike trip includes 2 minutes for unlocking and docking.
- Nearest stations are ranked by straight-line distance, not by walking distance.
- Availability is a snapshot: a bike or dock can be gone by the time you arrive.
- Prices and ride time limits of Metro Bike Share are not taken into account.

## Data and credits

- Station data: [Metro Bike Share](https://bikeshare.metro.net) GBFS feed
- Street routes and suggestions: [openrouteservice](https://openrouteservice.org) by HeiGIT
- Address search: [Nominatim](https://nominatim.org)
- Map data: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors

This is an unofficial project and not affiliated with LA Metro.

## License

[MIT](LICENSE)
