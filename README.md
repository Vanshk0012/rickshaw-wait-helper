# RDC Auto Stand — When Should I Leave?

A small Python command-line tool that helps **Piyush Sharma** (friend and regular commuter) decide when to leave home and reach the **RDC auto-rickshaw stand in Raj Nagar, Ghaziabad** for shared auto-rickshaw rides to **Bus Adda** or **Shaheed Sthal Metro**, based on departure waits recorded on **2026-12-30 (12:30–12:52)**.

- **Place:** RDC auto stand, Raj Nagar, Ghaziabad
- **Person:** Piyush Sharma (friend, regular commuter)
- **Date collected:** 2026-12-30 (12:30–12:52, 22 minutes)
- **Demo video (3 min):** [Watch screen recording on Google Drive](https://drive.google.com/file/d/1aakyBU_wPczUpG-f1tcUvaY8x7HlRwQ-/view?usp=sharing)

---

## How to Run

Requires Python 3 (standard library only — no packages, no APIs, no ML).

Interactive mode:
```bash
python3 wait_helper.py
```

Non-interactive mode (useful for quick checks):
```bash
python3 wait_helper.py --route "Bus Adda" --arrive 13:00
python3 wait_helper.py --route "Shaheed Sthal Metro" --arrive 13:10
```

Test with a different CSV file (e.g., to verify bad-row handling):
```bash
python3 wait_helper.py --file path/to/other.csv --route "Bus Adda" --arrive 13:00
```

---

## Real Output

Running against `data.csv` (20 rows recorded on `2026-12-30`):

```text
$ python3 wait_helper.py --route "Bus Adda" --arrive 13:00
Loaded 20 valid row(s) from data.csv.

WARNING: All data is from 1 day (2026-12-30). One day of data cannot predict other days, weather, or holidays.

Observed waits for 'Bus Adda' (60-min slots):
  12:00-12:59: 11 trip(s) | median 12.0 min | worst 14 min

--- Recommendation for Bus Adda (arrive by 13:00) ---
Slot used: 12:00-12:59 (11 trip(s))
Measured times: 5 min walk + 10 min ride

Typical (median wait = 12.0 min, rounded up to 12 min):
  Leave home by:       12:33
  Reach RDC stand by:  12:38

Safer (worst observed wait = 14 min):
  Leave home by:       12:31
  Reach RDC stand by:  12:36

Do NOT trust this for other days, weather, holidays, unrecorded routes, or time slots with little data.
```

```text
$ python3 wait_helper.py --route "Shaheed Sthal Metro" --arrive 13:10
Loaded 20 valid row(s) from data.csv.

WARNING: All data is from 1 day (2026-12-30). One day of data cannot predict other days, weather, or holidays.

Observed waits for 'Shaheed Sthal Metro' (60-min slots):
  12:00-12:59: 9 trip(s) | median 12.0 min | worst 14 min

--- Recommendation for Shaheed Sthal Metro (arrive by 13:10) ---
Slot used: 12:00-12:59 (9 trip(s))
Measured times: 5 min walk + 20 min ride

Typical (median wait = 12.0 min, rounded up to 12 min):
  Leave home by:       12:33
  Reach RDC stand by:  12:38

Safer (worst observed wait = 14 min):
  Leave home by:       12:31
  Reach RDC stand by:  12:36

Do NOT trust this for other days, weather, holidays, unrecorded routes, or time slots with little data.
```

---

## Editable Thresholds & Settings

All key numbers are named constants at the top of `wait_helper.py`:

| Setting | Default | Meaning |
|---|---|---|
| `WALK_TO_STAND_MINUTES` | `5` | Measured walk from home to RDC stand |
| `RIDE_TIMES_MINUTES` | `Bus Adda: 10`, `Shaheed Sthal Metro: 20` | Measured ride times |
| `MIN_PASSENGERS` / `MAX_PASSENGERS` | `1` / `8` | Valid passenger-count range |
| `MAX_REASONABLE_WAIT_MINUTES` | `60` | Drops implausible/typo wait durations |
| `TIME_SLOT_MINUTES` | `60` | Width of each time-of-day slot |
| `MIN_SAMPLES_FOR_SLOT` | `5` | Triggers a low-data warning below this count |
| `EXTRA_SAFETY_BUFFER_MINUTES` | `0` | Optional extra cushion before target arrival |

---

## Bad-Row Handling

If a CSV row has a missing required field, invalid date (`YYYY-MM-DD`), invalid time (`HH:MM`), departure before arrival, wait above `MAX_REASONABLE_WAIT_MINUTES`, non-integer or out-of-range passenger count, or unknown route, the tool **skips that row and prints the line number and exact reason**.

---

## What It Gets Wrong / Limitations

- **One day, one 22-minute window:** all 20 rows are from `2026-12-30` between `12:31` and `12:52`. It cannot predict morning/evening rush hours, weekends, holidays, rain, or other days.
- **No data outside `12:00–12:59`:** asking for an unrecorded time slot falls back to all recorded rows for that route (with a warning).
- **Clustered `12:52` departures:** 10 of the 20 rows in `data.csv` record `12:52` as the departure time (the end of the observation window).
- **Driver quote vs. logged loads:** the driver said he leaves without all 6 seats *"very rarely"*, yet 11 of the 20 rows show 3–5 passengers.
- **Fixed travel times:** walk (`5 min`) and ride times (`10 min` Bus Adda, `20 min` Shaheed Sthal Metro) are single measured values and do not adjust for traffic or metro entry delays.
- **No embedded photo timestamps:** the image files in `photos/` do not contain EXIF timestamps; `12:30` and `12:52` are recorded manually in `fieldwork.md`.
- **Why median instead of average or ML:** one unusually long wait skews an average more than a median, and 20 rows from one slot are far too little to train or test an ML model.

---

## Repo Structure

- `research.md` — problem statement, 2 existing solutions, 2 sources with notes
- `fieldwork.md` — observation details, conversations with Piyush and a driver, measured times
- `data.csv` — 20 departure rows (`date,rider_arrival_or_first_seat_time,departure_time,passengers,route,notes`)
- `photos/` — `stand_photo_1.jpg`, `stand_photo_2.jpg`
- `wait_helper.py` — CLI tool
- `reflection.md` — written without AI *(to be added by author)*
- `ai-chats/` — exported AI conversations used for research and code *(to be added by author)*
