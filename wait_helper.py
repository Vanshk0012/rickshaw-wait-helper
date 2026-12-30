"""When-to-leave helper for the RDC auto stand (Ghaziabad).

Reads self-collected departure timings from data.csv, skips bad rows with
reasons, groups waits by time slot, and uses median and worst observed waits
(plus measured walking and ride times) to suggest when to reach the stand.

No external libraries, no ML, no APIs.
"""

import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime

# --- Named settings & thresholds (edit these live during testing) ---
DATA_FILE = "data.csv"

# Measured travel times (minutes)
WALK_TO_STAND_MINUTES = 5
RIDE_TIMES_MINUTES = {
    "Bus Adda": 10,
    "Shaheed Sthal Metro": 20,
}

# Data validation thresholds
MIN_PASSENGERS = 1
MAX_PASSENGERS = 8
MAX_REASONABLE_WAIT_MINUTES = 60

# Grouping and warning thresholds
TIME_SLOT_MINUTES = 60
MIN_SAMPLES_FOR_SLOT = 5
EXTRA_SAFETY_BUFFER_MINUTES = 0


def parse_time_to_minutes(time_text):
    """Convert 'HH:MM' (24-hour) into minutes since midnight."""
    parsed = datetime.strptime(time_text.strip(), "%H:%M")
    return parsed.hour * 60 + parsed.minute


def normalize_route(route_text):
    """Match route name case-insensitively against RIDE_TIMES_MINUTES."""
    cleaned = route_text.strip().lower()
    for known_route in RIDE_TIMES_MINUTES:
        if known_route.lower() == cleaned:
            return known_route
    return None


def load_records(csv_path):
    """Read rows from csv_path, returning (valid_rows, skipped_messages)."""
    valid_rows = []
    skipped = []
    required_columns = [
        "date",
        "rider_arrival_or_first_seat_time",
        "departure_time",
        "passengers",
        "route",
    ]

    with open(csv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{csv_path} is empty or missing a header row.")

        missing_cols = [c for c in required_columns if c not in reader.fieldnames]
        if missing_cols:
            raise ValueError(
                f"{csv_path} is missing required column(s): {', '.join(missing_cols)}"
            )

        for line_num, row in enumerate(reader, start=2):
            # 1. Required fields present
            missing_vals = [c for c in required_columns if not (row.get(c) or "").strip()]
            if missing_vals:
                skipped.append(
                    f"Line {line_num}: missing field(s) {', '.join(missing_vals)}"
                )
                continue

            # 2. Valid date
            date_text = row["date"].strip()
            try:
                datetime.strptime(date_text, "%Y-%m-%d")
            except ValueError:
                skipped.append(f"Line {line_num}: invalid date '{date_text}' (expected YYYY-MM-DD)")
                continue

            # 3. Valid arrival & departure times
            arr_text = row["rider_arrival_or_first_seat_time"].strip()
            dep_text = row["departure_time"].strip()
            try:
                arr_min = parse_time_to_minutes(arr_text)
            except ValueError:
                skipped.append(f"Line {line_num}: invalid arrival time '{arr_text}' (expected HH:MM)")
                continue
            try:
                dep_min = parse_time_to_minutes(dep_text)
            except ValueError:
                skipped.append(f"Line {line_num}: invalid departure time '{dep_text}' (expected HH:MM)")
                continue

            # 4. Reasonable non-negative wait
            wait_min = dep_min - arr_min
            if wait_min < 0:
                skipped.append(
                    f"Line {line_num}: departure '{dep_text}' is before arrival '{arr_text}'"
                )
                continue
            if wait_min > MAX_REASONABLE_WAIT_MINUTES:
                skipped.append(
                    f"Line {line_num}: wait of {wait_min} min exceeds MAX_REASONABLE_WAIT_MINUTES ({MAX_REASONABLE_WAIT_MINUTES})"
                )
                continue

            # 5. Valid passenger count
            pax_text = row["passengers"].strip()
            try:
                passengers = int(pax_text)
            except ValueError:
                skipped.append(f"Line {line_num}: passengers '{pax_text}' is not a whole number")
                continue
            if not (MIN_PASSENGERS <= passengers <= MAX_PASSENGERS):
                skipped.append(
                    f"Line {line_num}: passengers {passengers} outside {MIN_PASSENGERS}..{MAX_PASSENGERS}"
                )
                continue

            # 6. Known route
            route = normalize_route(row["route"])
            if route is None:
                skipped.append(
                    f"Line {line_num}: unknown route '{row['route'].strip()}' "
                    f"(expected: {', '.join(RIDE_TIMES_MINUTES)})"
                )
                continue

            valid_rows.append(
                {
                    "line_num": line_num,
                    "date": date_text,
                    "arrival_min": arr_min,
                    "departure_min": dep_min,
                    "wait_min": wait_min,
                    "passengers": passengers,
                    "route": route,
                    "notes": (row.get("notes") or "").strip(),
                }
            )

    return valid_rows, skipped


def format_minutes(total_minutes):
    """Format minutes since midnight as 'HH:MM' (24-hour clock)."""
    wrapped = int(round(total_minutes)) % (24 * 60)
    return f"{wrapped // 60:02d}:{wrapped % 60:02d}"


def slot_start(minutes_since_midnight):
    """Return the start minute of the time slot containing this time."""
    return (minutes_since_midnight // TIME_SLOT_MINUTES) * TIME_SLOT_MINUTES


def slot_label(start_min):
    """Human-readable label for a time slot, e.g. '12:00-12:59'."""
    end_min = start_min + TIME_SLOT_MINUTES - 1
    return f"{format_minutes(start_min)}-{format_minutes(end_min)}"


def group_waits_by_slot(rows, route):
    """Group wait times (minutes) by time slot for a single route."""
    buckets = defaultdict(list)
    for row in rows:
        if row["route"] == route:
            buckets[slot_start(row["arrival_min"])].append(row["wait_min"])
    return dict(sorted(buckets.items()))


def summarize_waits(waits):
    """Return count, exact median, and worst (max) observed wait."""
    return {
        "count": len(waits),
        "median": statistics.median(waits),
        "worst": max(waits),
    }


def prompt_route():
    """Ask the user which route they are taking."""
    routes = list(RIDE_TIMES_MINUTES.keys())
    print("\nAvailable routes:")
    for idx, name in enumerate(routes, start=1):
        print(f"  {idx}. {name} ({RIDE_TIMES_MINUTES[name]} min ride)")
    raw = input("Choose route (number or name): ").strip()
    if raw.isdigit():
        choice = int(raw)
        if 1 <= choice <= len(routes):
            return routes[choice - 1]
    matched = normalize_route(raw)
    if matched is None:
        raise ValueError(f"Unknown route '{raw}'.")
    return matched


def prompt_arrival_time():
    """Ask the user what time they must arrive (24-hour HH:MM)."""
    raw = input("Time you must arrive (HH:MM, 24-hour, e.g. 13:15): ").strip()
    return raw


def main():
    parser = argparse.ArgumentParser(
        description="Suggest when to reach the RDC auto stand using recorded waits."
    )
    parser.add_argument(
        "--file",
        default=DATA_FILE,
        help=f"Path to CSV file (default: {DATA_FILE})",
    )
    parser.add_argument(
        "--route",
        help="Destination route (e.g. 'Bus Adda' or 'Shaheed Sthal Metro')",
    )
    parser.add_argument(
        "--arrive",
        help="Time you must arrive in 24-hour HH:MM format (e.g. 13:15)",
    )
    args = parser.parse_args()

    try:
        valid_rows, skipped = load_records(args.file)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Loaded {len(valid_rows)} valid row(s) from {args.file}.")
    if skipped:
        print(f"Skipped {len(skipped)} bad row(s):")
        for msg in skipped:
            print(f"  - {msg}")

    if not valid_rows:
        print("Error: no valid rows left to calculate waits.", file=sys.stderr)
        sys.exit(1)

    unique_dates = sorted({r["date"] for r in valid_rows})
    if len(unique_dates) == 1:
        print(
            f"\nWARNING: All data is from 1 day ({unique_dates[0]}). "
            "One day of data cannot predict other days, weather, or holidays."
        )

    # Pick route and target arrival time
    try:
        if args.route:
            route = normalize_route(args.route)
            if route is None:
                raise ValueError(
                    f"Unknown route '{args.route}'. "
                    f"Choose from: {', '.join(RIDE_TIMES_MINUTES)}"
                )
        else:
            route = prompt_route()

        arrive_text = args.arrive if args.arrive else prompt_arrival_time()
        arrive_min = parse_time_to_minutes(arrive_text)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    ride_min = RIDE_TIMES_MINUTES[route]
    slot_buckets = group_waits_by_slot(valid_rows, route)

    if not slot_buckets:
        print(f"\nNo valid rows recorded for route '{route}'.", file=sys.stderr)
        sys.exit(1)

    print(f"\nObserved waits for '{route}' ({TIME_SLOT_MINUTES}-min slots):")
    for s_min, waits in slot_buckets.items():
        stats = summarize_waits(waits)
        low_note = " [low data]" if stats["count"] < MIN_SAMPLES_FOR_SLOT else ""
        print(
            f"  {slot_label(s_min)}: {stats['count']} trip(s) | "
            f"median {stats['median']:.1f} min | worst {stats['worst']} min{low_note}"
        )

    # Estimate which slot the rider would hit when reaching the stand
    # (before subtracting wait time).
    approx_stand_target = arrive_min - ride_min - EXTRA_SAFETY_BUFFER_MINUTES
    target_slot = slot_start(approx_stand_target)

    used_fallback = False
    if target_slot in slot_buckets:
        active_waits = slot_buckets[target_slot]
        active_label = slot_label(target_slot)
    else:
        used_fallback = True
        active_waits = [w for waits in slot_buckets.values() for w in waits]
        active_label = "all recorded slots for this route (no data for target slot)"

    stats = summarize_waits(active_waits)

    if used_fallback:
        print(
            f"\nWARNING: No recorded rows for time slot {slot_label(target_slot)}. "
            "Falling back to all recorded rows for this route — treat this estimate "
            "with extra caution."
        )

    if stats["count"] < MIN_SAMPLES_FOR_SLOT:
        print(
            f"\nWARNING: Only {stats['count']} valid row(s) in {active_label} "
            f"(threshold MIN_SAMPLES_FOR_SLOT = {MIN_SAMPLES_FOR_SLOT}). "
            "Too few entries to rely on."
        )

    # Round median wait UP to the nearest whole minute so we don't suggest leaving late.
    typical_wait_whole = math.ceil(stats["median"])
    worst_wait_whole = stats["worst"]

    typical_stand_min = arrive_min - ride_min - EXTRA_SAFETY_BUFFER_MINUTES - typical_wait_whole
    typical_home_min = typical_stand_min - WALK_TO_STAND_MINUTES

    safe_stand_min = arrive_min - ride_min - EXTRA_SAFETY_BUFFER_MINUTES - worst_wait_whole
    safe_home_min = safe_stand_min - WALK_TO_STAND_MINUTES

    print(f"\n--- Recommendation for {route} (arrive by {format_minutes(arrive_min)}) ---")
    print(f"Slot used: {active_label} ({stats['count']} trip(s))")
    print(
        f"Measured times: {WALK_TO_STAND_MINUTES} min walk + {ride_min} min ride"
        + (
            f" + {EXTRA_SAFETY_BUFFER_MINUTES} min buffer"
            if EXTRA_SAFETY_BUFFER_MINUTES
            else ""
        )
    )
    print(
        f"\nTypical (median wait = {stats['median']:.1f} min, rounded up to {typical_wait_whole} min):"
    )
    print(f"  Leave home by:       {format_minutes(typical_home_min)}")
    print(f"  Reach RDC stand by:  {format_minutes(typical_stand_min)}")
    print(f"\nSafer (worst observed wait = {worst_wait_whole} min):")
    print(f"  Leave home by:       {format_minutes(safe_home_min)}")
    print(f"  Reach RDC stand by:  {format_minutes(safe_stand_min)}")
    print(
        "\nDo NOT trust this for other days, weather, holidays, unrecorded routes, "
        "or time slots with little data."
    )


if __name__ == "__main__":
    main()
