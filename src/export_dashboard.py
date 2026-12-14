# %%
# Block 1: Paths and arguments
"""Export newly added cleanup cases for the dashboard at web/dashboard/.

Run after normalize.py and export_web.py, on the same snapshot:
    .venv/bin/python src/export_dashboard.py --snapshot YYYY-MM-DD

GeoTracker has no "date entered" column, so the only way to know a case is new
is to remember what was there before. Each run compares today's open cases with
the list the previous run saved (seen.json), then saves a new list.

    --previous PATH   the seen.json from the previous run
    (omitted)         start from src/first_seen_seed.csv, built from the
                      2026-08-10 and 2026-12-09 snapshots
"""
import argparse
import csv
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

try:
    ROOT = Path(__file__).resolve().parents[1]
    _IN_SCRIPT = True
except NameError:
    ROOT = Path.cwd()
    if ROOT.name in ("notebooks", "src"):
        ROOT = ROOT.parent
    _IN_SCRIPT = False

if _IN_SCRIPT and "ipykernel" not in sys.modules:
    parser = argparse.ArgumentParser(description="Export new sites for the dashboard.")
    parser.add_argument("--snapshot", default=date.today().isoformat(),
                        help="Processed snapshot folder, YYYY-MM-DD. Defaults to today.")
    parser.add_argument("--previous", type=Path, default=None,
                        help="seen.json from the previous run. Omit to start from the seed.")
    parser.add_argument("--max-new", type=int, default=40,
                        help="Stop if one run finds more new cases than this.")
    args = parser.parse_args()
    SNAPSHOT, PREVIOUS, MAX_NEW = args.snapshot, args.previous, args.max_new
else:
    SNAPSHOT, PREVIOUS, MAX_NEW = "2026-12-09", None, 40    # interactive default

PROC = ROOT / "data" / "processed" / SNAPSHOT
RAW_SITES = ROOT / "data" / "raw" / "snapshots" / SNAPSHOT / "sites.txt"
SITES_JSON = ROOT / "web" / "data" / "sites.json"
SEED = ROOT / "src" / "first_seen_seed.csv"
OUT_DIR = ROOT / "web" / "dashboard" / "data"


# %%
# Block 2: The decisions
# DECISION (Syon): A case is new on the first day it is an active cleanup case,
# unless it was already open under another program.
# SYON: Geotracker inputs cases long after they have been dealt with.

# DECISION (Syon): The home page shows this many days; "show more" goes to LIST_DAYS.
# SYON: Cleaner UI flow
HOME_DAYS = 30
LIST_DAYS = 90

# If runs were missed for longer than this, a case's date is shown as a range
# ("between Dec 9 and Dec 20") instead of as the day we happened to see it.
MAX_GAP_DAYS = 7
# A shorter gap than that still leaves some doubt, so the date gets an "about".
# Two days allows for one missed night.
EXACT_GAP_DAYS = 2

# Guard. If the open list shrinks this much in one run, the input is damaged.
# Saving it would make every missing case look new when it comes back.
MAX_OPEN_DROP = 0.05


# %%
# Block 3: Today's cases
sites = pd.read_parquet(PROC / "sites.parquet")
events = pd.read_parquet(PROC / "events.parquet")

# export_web.py already decides what "active" means and cleans names, addresses
# and counties. Reusing its output keeps the two websites in agreement.
web = json.loads(SITES_JSON.read_text(encoding="utf-8"))
if web["snapshot"] != SNAPSHOT:
    raise ValueError(f"sites.json is from {web['snapshot']}, not {SNAPSHOT}; "
                     "run export_web.py first")
active = {s["id"]: s for s in web["sites"]}

# Open under ANY program, so that relabeling a landfill case as a cleanup case
# doesn't make it look new. 44 cases were relabeled this way in fall 2026.
open_now = set(sites.loc[sites["STATUS_NORM"].str.startswith("OPEN"), "GLOBAL_ID"])
if not active.keys() <= open_now:
    raise ValueError("some active cases are not in the open list")
print(f"snapshot {SNAPSHOT}: {len(active):,} active cleanup cases, "
      f"{len(open_now):,} open in any program")


# %%
# Block 4: What the previous run saw
# added[id] = {"added": date, "after": date or None, "how": seen | estimated | range}
if PREVIOUS:
    state = json.loads(PREVIOUS.read_text(encoding="utf-8"))
    prev_snapshot, prev_open, added = state["snapshot"], set(state["open"]), state["added"]
else:
    with SEED.open(encoding="utf-8", newline="") as f:
        prev_snapshot = f.readline().removeprefix("# snapshot ").strip()
        rows = list(csv.DictReader(f))
    prev_open = {r["id"] for r in rows}
    added = {r["id"]: {"added": r["added"], "after": r["after"] or None, "how": r["how"]}
             for r in rows if r["added"]}

date.fromisoformat(prev_snapshot)           # raises if the saved list is malformed
print(f"previous: {PREVIOUS or SEED.name}, snapshot {prev_snapshot}, {len(prev_open):,} open")

if prev_snapshot > SNAPSHOT:
    raise ValueError(f"previous list ({prev_snapshot}) is newer than {SNAPSHOT}")
if len(open_now) < len(prev_open) * (1 - MAX_OPEN_DROP):
    raise ValueError(f"open cases fell from {len(prev_open):,} to {len(open_now):,}")


# %%
# Block 5: Find the new ones
new_ids = sorted(active.keys() - prev_open)
print(f"new since {prev_snapshot}: {len(new_ids)}")
for i in new_ids:
    print(f"  {i}  {active[i]['name']}, {active[i]['city']}")

if len(new_ids) > MAX_NEW:
    raise ValueError(f"{len(new_ids)} new cases in one run (limit {MAX_NEW}). The usual "
                     "rate is about 25 a month, so check for a bulk relabeling. "
                     "If they are real, re-run with a higher --max-new.")

gap = (date.fromisoformat(SNAPSHOT) - date.fromisoformat(prev_snapshot)).days
how = "range" if gap > MAX_GAP_DAYS else "estimated" if gap > EXACT_GAP_DAYS else "seen"

# A case that closes drops out here, so if it reopens later it counts as new.
added = {i: v for i, v in added.items() if i in open_now}
for i in new_ids:
    added[i] = {"added": SNAPSHOT, "after": prev_snapshot, "how": how}


# %%
# Block 6: Details for the cases on the page
def days_ago(d: str) -> int:
    return (date.fromisoformat(SNAPSHOT) - date.fromisoformat(d)).days


shown = [i for i in added if i in active and days_ago(added[i]["added"]) <= LIST_DAYS]

raw = pd.read_csv(
    RAW_SITES, sep="\t", encoding="cp1252", encoding_errors="replace",
    quoting=csv.QUOTE_NONE, dtype=str,
    usecols=["GLOBAL_ID", "POTENTIAL_CONTAMINANTS_OF_CONCERN", "SITE_HISTORY"],
).set_index("GLOBAL_ID")
agency = sites.set_index("GLOBAL_ID")["LEAD_AGENCY"]

# The latest open or reopen event says when the case opened and which it was.
last_event = (
    events[events["BUCKET"].isin(["NEW_CASE", "REOPEN"])]
    .sort_values("EVENT_DATE")
    .drop_duplicates("GLOBAL_ID", keep="last")
    .set_index("GLOBAL_ID")
)


def text(v) -> str | None:
    """Collapse whitespace; blank or missing becomes null."""
    if pd.isna(v):
        return None
    # Many empty histories hold a lone control character (\x01), not a blank.
    printable = "".join(c if c.isprintable() else " " for c in str(v))
    return " ".join(printable.split()) or None


records = []
for i in shown:
    s = active[i]
    ev = last_event.loc[i] if i in last_event.index else None
    records.append({
        "id": i,
        "name": s["name"],
        "addr": s["addr"],
        "city": s["city"],
        "county": s["county"],
        "county_inferred": s["county_inferred"],
        "type": s["type"],
        "status": s["status"],
        "status_date": s["status_date"],
        "added": added[i]["added"],
        "added_after": added[i]["after"],
        "added_how": added[i]["how"],
        "event": None if ev is None else ev["BUCKET"],
        "event_date": None if ev is None else ev["EVENT_DATE"].date().isoformat(),
        "lead_agency": text(agency.get(i)),
        "contaminants": text(raw.at[i, "POTENTIAL_CONTAMINANTS_OF_CONCERN"]),
        "history": text(raw.at[i, "SITE_HISTORY"]),
    })
records.sort(key=lambda r: (r["added"], r["id"]), reverse=True)

n_home = sum(days_ago(r["added"]) <= HOME_DAYS and r["added_how"] != "range" for r in records)
print(f"on the page: {n_home} in the last {HOME_DAYS} days, {len(records)} in {LIST_DAYS}")
print("dates:", pd.Series([r["added_how"] for r in records], dtype=object).value_counts().to_dict())


# %%
# Block 7: Write
def write(name: str, payload: dict) -> None:
    path = OUT_DIR / name
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
                    encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1e3:.0f} KB)")


OUT_DIR.mkdir(parents=True, exist_ok=True)
write("new_sites.json", {
    "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "snapshot": SNAPSHOT,
    "home_days": HOME_DAYS,
    "list_days": LIST_DAYS,
    "active_count": len(active),
    "sites": records,
})
# Read by the next run, never by the page.
write("seen.json", {"snapshot": SNAPSHOT, "open": sorted(open_now), "added": added})
