"""Command-line entry point.

A position can be given as coordinates ("34.04855,-118.25905") or as an address.

Examples:
    python main.py bikes --at "34.04855,-118.25905" -k 3
    python main.py bikes --at "Union Station, Los Angeles" --ebike
    python main.py docks --at "Union Station, Los Angeles" --map docks.html
    python main.py route --start "Union Station, Los Angeles" --goal "Crypto.com Arena, Los Angeles" --map route.html

Add --feed-dir tests/fixtures/live to use a saved feed instead of the live feed.
For the web app run:  streamlit run app.py
"""

import argparse

from bikeshare_navigator.feed import load_live_stations, load_stations_from_dir
from bikeshare_navigator.geocode import geocode
from bikeshare_navigator.mapview import route_map, stations_map
from bikeshare_navigator.planner import RENTAL_OVERHEAD_MIN, TripPlan, plan_trip
from bikeshare_navigator.routing import make_router
from bikeshare_navigator.search import nearest_with_bikes, nearest_with_docks


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--feed-dir", help="use a saved feed instead of the live feed")
    common.add_argument("--map", metavar="FILE", help="also save a map as HTML file, e.g. route.html")
    common.add_argument("-k", type=int, default=3, help="number of stations (default: 3)")

    parser = argparse.ArgumentParser(description="Metro Bike Share navigator for Los Angeles.")
    commands = parser.add_subparsers(dest="command", required=True)

    bikes = commands.add_parser("bikes", parents=[common], help="nearest stations with available bikes")
    bikes.add_argument("--at", required=True, help="your position (coordinates or address)")
    bikes.add_argument("--ebike", action="store_true", help="only stations with e-bikes")

    docks = commands.add_parser("docks", parents=[common], help="nearest stations with free docks")
    docks.add_argument("--at", required=True, help="your position (coordinates or address)")

    route = commands.add_parser("route", parents=[common], help="plan a trip on foot and by bike")
    route.add_argument("--start", required=True, help="start (coordinates or address)")
    route.add_argument("--goal", required=True, help="goal (coordinates or address)")
    route.add_argument("--ebike", action="store_true", help="only use e-bikes")
    return parser


def print_nearest(command: str, matches) -> None:
    if not matches:
        print("No matching station found.")
    for rank, match in enumerate(matches, start=1):
        s = match.station
        if command == "bikes":
            count = f"{s.bikes_available:>2} bikes ({s.electric_bikes} electric)"
        else:
            count = f"{s.docks_available:>2} docks"
        print(f"{rank}. {s.name:<40} {match.distance_km:5.2f} km   {count}")


def print_plan(plan: TripPlan, router_name: str) -> None:
    walk_minutes = plan.walk_only.duration_min
    if plan.mode == "walk":
        print(f"Recommendation: walk ({walk_minutes:.0f} min, {plan.walk_only.distance_km:.1f} km)")
    else:
        ride = "e-bike" if plan.legs[1].mode == "ebike" else "bike"
        print(f"Recommendation: {ride} ({plan.total_duration_min:.0f} min instead of {walk_minutes:.0f} min on foot)")
        for number, (leg, text) in enumerate(zip(plan.legs, plan.leg_descriptions()), start=1):
            print(f"  {number}. {leg.mode:<5} {leg.distance_km:5.1f} km {leg.duration_min:4.0f} min  {text}")
        print(f"  + {RENTAL_OVERHEAD_MIN:.0f} min for unlocking and docking")
    print(f"Routing: {'straight-line estimate' if plan.estimated else router_name}")


def main() -> None:
    args = build_parser().parse_args()
    stations = load_stations_from_dir(args.feed_dir) if args.feed_dir else load_live_stations()

    if args.command == "route":
        router = make_router()
        start, goal = geocode(args.start), geocode(args.goal)
        plan = plan_trip(stations, start, goal, router, args.k, electric_only=args.ebike)
        print_plan(plan, router.name)
        fmap = route_map(plan, start, goal)
    else:
        position = geocode(args.at)
        if args.command == "bikes":
            matches = nearest_with_bikes(stations, *position, args.k, electric_only=args.ebike)
        else:
            matches = nearest_with_docks(stations, *position, args.k)
        print_nearest(args.command, matches)
        fmap = stations_map(matches, position)

    if args.map:
        fmap.save(args.map)
        print(f"Map saved to {args.map}")


if __name__ == "__main__":
    main()
