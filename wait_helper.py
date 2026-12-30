"""When-to-leave helper for the RDC auto stand (Ghaziabad).

Part 1: Named settings at the top + CSV loading with bad-row validation.
No external libraries, no ML, no APIs.
"""

import csv
import sys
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


def main():
    csv_path = sys.argv[1] if len(sys.argv) > 1 else DATA_FILE
    valid_rows, skipped = load_records(csv_path)

    print(f"Loaded {len(valid_rows)} valid row(s) from {csv_path}.")
    if skipped:
        print(f"Skipped {len(skipped)} bad row(s):")
        for msg in skipped:
            print(f"  - {msg}")


if __name__ == "__main__":
    main()
