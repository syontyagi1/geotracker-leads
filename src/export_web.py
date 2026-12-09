# %%
# Block 1: Paths and arguments
"""Export active cleanup cases to web/data/sites.json for the county browser.

Run after normalize.py:
    .venv/bin/python src/export_web.py --snapshot YYYY-MM-DD
"""
import argparse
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
    parser = argparse.ArgumentParser(description="Export active sites for the web.")
    parser.add_argument("--snapshot", default=date.today().isoformat(),
                        help="Processed snapshot folder, YYYY-MM-DD. Defaults to today.")
    SNAPSHOT = parser.parse_args().snapshot
else:
    SNAPSHOT = "2026-12-09"      # interactive default

PROC = ROOT / "data" / "processed" / SNAPSHOT
OUT = ROOT / "web" / "data" / "sites.json"

if not (PROC / "sites.parquet").exists():
    raise FileNotFoundError(f"no processed snapshot at {PROC}; run normalize.py first")

sites = pd.read_parquet(PROC / "sites.parquet")
events = pd.read_parquet(PROC / "events.parquet")
manifest = json.loads((PROC / "manifest.json").read_text())
print(f"snapshot {SNAPSHOT}: {len(sites):,} sites, {len(events):,} events")


# %%
# Block 2: The two decisions
CASE_TYPES = ["LUST Cleanup Site", "Cleanup Program Site"]

# DECISION (Syon): what counts as an active case.
# SYON: replace this line with why "starts with OPEN" and not the buckets.
ACTIVE_PREFIX = "OPEN"

# DECISION (Syon): how far back a New/Reopened event earns a badge.
# SYON: replace this line with why 90 days and not 30.
BADGE_WINDOW_DAYS = 90
BADGE_BUCKETS = ["NEW_CASE", "REOPEN"]   # same labels as Track A

# Guards. Outside these, the input is not what we assumed: stop, don't deploy.
EXPECTED_ROWS = (5_000, 8_000)
MAX_UNKNOWN_COUNTY = 25
CITY_COUNTY_AGREEMENT = 0.95


# %%
# Block 3: Active filter
active = sites[
    sites["CASE_TYPE"].isin(CASE_TYPES)
    & sites["STATUS_NORM"].str.startswith(ACTIVE_PREFIX)
].copy()
print(f"active cases: {len(active):,}")
print(active["CASE_TYPE"].value_counts().to_dict())

if not EXPECTED_ROWS[0] <= len(active) <= EXPECTED_ROWS[1]:
    raise ValueError(f"active count {len(active):,} outside {EXPECTED_ROWS}")
if active["GLOBAL_ID"].duplicated().any():
    raise ValueError("duplicate GLOBAL_ID among active sites")


# %%
# Block 4: Fill missing county from city
# Newer cases often have a null COUNTY. Every other site in the file is a
# vote for which county a city is in; a city is used only if one county wins
# at least 95% of its votes.
city_key = sites["CITY"].str.upper().str.strip()
votes = (
    pd.DataFrame({"city": city_key, "county": sites["COUNTY_CLEAN"]})
    .dropna()
    .value_counts()
    .reset_index(name="n")
)
votes["share"] = votes["n"] / votes.groupby("city")["n"].transform("sum")
city_to_county = (
    votes[votes["share"] >= CITY_COUNTY_AGREEMENT]
    .set_index("city")["county"]
)

missing = active["COUNTY_CLEAN"].isna()
active["COUNTY_INFERRED"] = missing
active.loc[missing, "COUNTY_CLEAN"] = (
    active.loc[missing, "CITY"].str.upper().str.strip().map(city_to_county)
)
unknown = active["COUNTY_CLEAN"].isna()
print(f"county null: {int(missing.sum())}, filled from city: "
      f"{int(missing.sum() - unknown.sum())}, still unknown: {int(unknown.sum())}")

if unknown.sum() > MAX_UNKNOWN_COUNTY:
    raise ValueError(f"{int(unknown.sum())} active sites with no county")
active["COUNTY_CLEAN"] = active["COUNTY_CLEAN"].fillna("UNKNOWN")


# %%
# Block 5: Display fields
def clean(s: pd.Series) -> pd.Series:
    """Strip whitespace and turn empty strings into nulls."""
    return s.fillna("").astype(str).str.strip().replace("", pd.NA)


active["ADDR"] = clean(
    active["STREET_NUMBER"].fillna("") + " " + active["STREET_NAME"].fillna("")
)
# Name falls back to street address, then GLOBAL_ID, so no card is blank.
active["NAME"] = (
    clean(active["BUSINESS_NAME"])
    .fillna(active["ADDR"])
    .fillna(active["GLOBAL_ID"])
)
# Cities arrive as both "CHICO" and "Eureka"; only title-case the all-caps ones.
active["CITY_DISPLAY"] = clean(active["CITY"]).map(
    lambda c: c.title() if isinstance(c, str) and c.isupper() else c
)
# Show GeoTracker's own label, minus the leading asterisk some carry.
active["STATUS_DISPLAY"] = clean(active["STATUS"].str.lstrip("* "))

print(f"name from address: {int(active['BUSINESS_NAME'].isna().sum())}, "
      f"no address: {int(active['ADDR'].isna().sum())}")


# %%
# Block 6: Badge
# Window is measured back from the snapshot date, not the clock, so re-running
# an old snapshot gives the same answer.
window_end = pd.Timestamp(SNAPSHOT)
window_start = window_end - pd.Timedelta(days=BADGE_WINDOW_DAYS)

recent = events[
    events["BUCKET"].isin(BADGE_BUCKETS)
    & events["CASE_TYPE"].isin(CASE_TYPES)
    & (events["EVENT_DATE"] >= window_start)   # inclusive: "within 90 days"
    & (events["EVENT_DATE"] <= window_end)
]
# One badge per site: its most recent event. On a same-day tie, NEW_CASE wins.
latest = (
    recent.assign(_rank=recent["BUCKET"].map({"NEW_CASE": 0, "REOPEN": 1}))
    .sort_values(["EVENT_DATE", "_rank"], ascending=[False, True])
    .drop_duplicates("GLOBAL_ID")
    .set_index("GLOBAL_ID")
)
active["BADGE_EVENT"] = active["GLOBAL_ID"].map(latest["BUCKET"])
active["BADGE_DATE"] = active["GLOBAL_ID"].map(latest["EVENT_DATE"])

n_badge = int(active["BADGE_EVENT"].notna().sum())
print(f"badge window {window_start.date()} to {window_end.date()}: "
      f"{len(latest)} sites with events, {n_badge} of them active")
print(active["BADGE_EVENT"].value_counts().to_dict())


# %%
# Block 7: Write sites.json
def iso(ts) -> str | None:
    return None if pd.isna(ts) else ts.date().isoformat()


def text(v) -> str | None:
    return None if pd.isna(v) else str(v)


records = []
for r in active.sort_values(["COUNTY_CLEAN", "NAME"]).itertuples(index=False):
    records.append({
        "id": r.GLOBAL_ID,
        "name": text(r.NAME),
        "addr": text(r.ADDR),
        "city": text(r.CITY_DISPLAY),
        "county": r.COUNTY_CLEAN,
        "county_inferred": bool(r.COUNTY_INFERRED),
        "type": r.CASE_TYPE,
        "status": text(r.STATUS_DISPLAY),
        "status_date": iso(r.STATUS_DATE),
        "badge": None if pd.isna(r.BADGE_EVENT)
                 else {"event": r.BADGE_EVENT, "date": iso(r.BADGE_DATE)},
    })

payload = {
    "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "snapshot": SNAPSHOT,
    "max_status_date": manifest["max_status_date"],
    "badge_window_days": BADGE_WINDOW_DAYS,
    "count": len(records),
    "sites": records,
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
               encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)}: {len(records):,} sites, "
      f"{active['COUNTY_CLEAN'].nunique()} counties, {n_badge} badges, "
      f"{OUT.stat().st_size / 1e6:.2f} MB")
