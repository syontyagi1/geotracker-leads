# %%
#Block 1: Paths and Constraints
import argparse
import csv
import json
import re
import sys
from datetime import date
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
    parser = argparse.ArgumentParser(description="Normalize a GeoTracker snapshot.")
    parser.add_argument(
        "--snapshot",
        default=date.today().isoformat(),
        help="Snapshot folder name, YYYY-MM-DD. Defaults to today.",
    )
    SNAPSHOT = parser.parse_args().snapshot
else:
    SNAPSHOT = "2026-08-10"      # interactive default

RAW = ROOT / "data" / "raw" / "snapshots" / SNAPSHOT
PROC = ROOT / "data" / "processed" / SNAPSHOT

if not RAW.exists():
    raise FileNotFoundError(f"no snapshot at {RAW}")
PROC.mkdir(parents=True, exist_ok=True)

print(f"snapshot {SNAPSHOT}")
print(f"reading  {RAW}")
print(f"writing  {PROC}")


# %%
# Block 2: The Reader
def read_tsv(path: Path, encoding: str, expected_fields: int) -> pd.DataFrame:
    """Read a GeoTracker tab-delimited export with structural guards."""
    df = pd.read_csv(
        path,
        sep="\t",
        dtype=str,
        encoding=encoding,
        encoding_errors="replace",
        quoting=csv.QUOTE_NONE,
        low_memory=False,
        na_values=[""],
    )
    df.columns = [c.strip().upper() for c in df.columns]

    if len(df.columns) != expected_fields:
        raise ValueError(
            f"{path.name}: expected {expected_fields} columns, got {len(df.columns)}"
        )

    with open(path, "rb") as f:
        file_rows = sum(1 for _ in f) - 1
    if len(df) != file_rows:
        raise ValueError(
            f"{path.name}: pandas read {len(df):,} rows, file has {file_rows:,}"
        )

    mangled = df.apply(lambda s: s.str.count("\ufffd").sum()).sum()
    print(f"{path.name}: {len(df):,} rows, {len(df.columns)} cols, "
          f"{mangled} replacement chars")
    return df


sites_raw = read_tsv(RAW / "sites.txt", "cp1252", 47)
hist_raw = read_tsv(RAW / "status_history.txt", "utf-8", 3)


# %%
# Block 3: Column Subset
SITE_COLS = [
    "GLOBAL_ID", "BUSINESS_NAME", "STREET_NUMBER", "STREET_NAME", "CITY",
    "COUNTY", "LATITUDE", "LONGITUDE", "CASE_TYPE", "STATUS", "STATUS_DATE",
    "LEAD_AGENCY", "LOCAL_AGENCY", "BEGIN_DATE", "FACILITY_PROJECT_SUBTYPE",
]

missing = set(SITE_COLS) - set(sites_raw.columns)
if missing:
    raise KeyError(f"sites.txt missing columns: {sorted(missing)}")

sites = sites_raw[SITE_COLS].copy()
hist = hist_raw[["GLOBAL_ID", "STATUS", "STATUS_DATE"]].copy()
print(f"sites {sites.shape}, hist {hist.shape}")


# %%
# Block 4: Keys
for df in (sites, hist):
    df["GLOBAL_ID"] = df["GLOBAL_ID"].str.strip()

sites["COUNTY_CLEAN"] = sites["COUNTY"].str.strip().str.upper()
for col in ["BUSINESS_NAME", "CITY", "STREET_NAME"]:
    sites[col] = sites[col].str.strip()

n_dupe = sites["GLOBAL_ID"].duplicated().sum()
print(f"duplicate GLOBAL_ID in sites: {n_dupe}")
if n_dupe:
    raise ValueError("GLOBAL_ID not unique in sites.txt")

orphans = set(hist["GLOBAL_ID"]) - set(sites["GLOBAL_ID"])
print(f"history IDs absent from sites: {len(orphans)}")



# %%
#Block 5:
UPPER = pd.Timestamp(date.today()) + pd.Timedelta(days=7)
LOWER = pd.Timestamp("1940-01-01")

hist["STATUS_DATE"] = pd.to_datetime(hist["STATUS_DATE"], errors="coerce")
print(f"STATUS_DATE null after coerce: {hist['STATUS_DATE'].isna().sum():,}")

bad_date = (hist["STATUS_DATE"] > UPPER) | (hist["STATUS_DATE"] < LOWER)
n_bad_date = int(bad_date.sum())
print(f"out-of-range dates: {n_bad_date}")
print(hist.loc[bad_date, "STATUS_DATE"].sort_values().tail(8).tolist())

hist = hist[~bad_date & hist["STATUS_DATE"].notna()].copy()
print(f"events retained: {len(hist):,}")

for col in ["STATUS_DATE", "BEGIN_DATE"]:
    sites[col] = pd.to_datetime(sites[col], errors="coerce")
    print(f"sites.{col}: {sites[col].isna().sum():,} null")



# %%
# Block 6: Status Normalization
def norm_status(s) -> str:
    if pd.isna(s):
        return ""
    s = str(s)
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    s = s.lstrip("* ").strip()
    return re.sub(r"\s+", " ", s).upper()


hist["STATUS_NORM"] = hist["STATUS"].map(norm_status)
sites["STATUS_NORM"] = sites["STATUS"].map(norm_status)

print(f"raw distinct:        {hist['STATUS'].nunique()}")
print(f"normalized distinct: {hist['STATUS_NORM'].nunique()}")

collapsed = hist.groupby("STATUS_NORM")["STATUS"].nunique().loc[lambda s: s > 1]
print(collapsed)



# %%
# Block 7: Status Grouping
STATUS_GROUPING = {
    "": "OTHER_STATUS",
    "ABANDONED SWT": "OTHER_STATUS",
    "ACTIVE": "OTHER_STATUS",
    "ACTIVE - CAF": "OTHER_STATUS",
    "ACTIVE - PERMITTED": "OTHER_STATUS",
    "ACTIVE - UNPERMITTED": "OTHER_STATUS",
    "ACTIVE - UNREGULATED": "OTHER_STATUS",
    "ACTIVE - WDR": "OTHER_STATUS",
    "COMPLETED": "CLOSED",
    "COMPLETED - CASE CLOSED": "CLOSED",
    "DRAFT - CAF": "OTHER_STATUS",
    "DRAFT - UNREGULATED": "OTHER_STATUS",
    "DRAFT - WDR": "OTHER_STATUS",
    "FEDERALLY OWNED SWT": "OTHER_STATUS",
    "HISTORIC": "OTHER_STATUS",
    "HISTORICAL": "OTHER_STATUS",
    "HISTORICAL - CAF": "OTHER_STATUS",
    "HISTORICAL - UNREGULATED": "OTHER_STATUS",
    "HISTORICAL - WDR": "OTHER_STATUS",
    "IN COMPLIANCE - STATE EXEMPT USTS": "OTHER_STATUS",
    "IN COMPLIANCE - TEMPORARY CLOSURE": "OTHER_STATUS",
    "IN COMPLIANCE - USTS CLOSED IN PLACE": "OTHER_STATUS",
    "IN COMPLIANCE - USTS IN SERVICE": "OTHER_STATUS",
    "IN COMPLIANCE - USTS REMOVED": "OTHER_STATUS",
    "INACTIVE": "OTHER_STATUS",
    "INACTIVE - PERMITTED": "OTHER_STATUS",
    "INACTIVE - UNPERMITTED": "OTHER_STATUS",
    "INFORMATIONAL ITEM / REVIEW COMPLETE": "OTHER_STATUS",
    "MONITORING DISCONTINUED": "CLOSED",
    "NEVER ACTIVE - UNREGULATED": "OTHER_STATUS",
    "NEVER ACTIVE - WDR": "OTHER_STATUS",
    "NO EVIDENCE OF USTS EVER PRESENT": "OTHER_STATUS",
    "NOT APPLICABLE": "OTHER_STATUS",
    "OPEN": "OPEN_OTHER",
    "OPEN - ACTIVE": "OPEN_OTHER",
    "OPEN - ASSESSMENT & INTERIM REMEDIAL ACTION": "OPEN_OTHER",
    "OPEN - CASE BEGIN DATE": "NEW_CASE",
    "OPEN - CLOSED/WITH MONITORING": "OPEN_OTHER",
    "OPEN - CLOSING/WITH MONITORING": "OPEN_OTHER",
    "OPEN - ELIGIBLE FOR CLOSURE": "OPEN_OTHER",
    "OPEN - INACTIVE": "OPEN_OTHER",
    "OPEN - LONG TERM MANAGEMENT": "OPEN_OTHER",
    "OPEN - NEED ADDITIONAL INFORMATION": "OPEN_OTHER",
    "OPEN - OPERATING": "OTHER_STATUS",
    "OPEN - PROPOSED": "OTHER_STATUS",
    "OPEN - REFERRED": "OPEN_OTHER",
    "OPEN - REMEDIATION": "OPEN_OTHER",
    "OPEN - REOPEN CASE": "REOPEN",
    "OPEN - SAMPLING POINT": "OTHER_STATUS",
    "OPEN - SITE ASSESSMENT": "OPEN_OTHER",
    "OPEN - STAFF REVIEW": "OPEN_OTHER",
    "OPEN - TRANSFERRED TO OTHER AGENCY": "OPEN_OTHER",
    "OPEN - VERIFICATION MONITORING": "OPEN_OTHER",
    "OUT OF COMPLIANCE - MANAGED UNDER LUST CASE": "OTHER_STATUS",
    "OUT OF COMPLIANCE - USTS WITH PRODUCT": "OTHER_STATUS",
    "OUT OF COMPLIANCE - USTS WITH UNKNOWN PRODUCT STATUS": "OTHER_STATUS",
    "OUT OF COMPLIANCE - USTS WITHOUT PRODUCT": "OTHER_STATUS",
    "PENDING REVIEW": "OTHER_STATUS",
    "PRE-TITLE 27 CAI - CLOSED/NO MONITORING": "CLOSED",
    "PRE-TITLE 27 CAI - CLOSED/WITH MONITORING": "CLOSED",
    "PRE-TITLE 27 CAI - COMPLETED - CASE CLOSED/NO MONITORING": "CLOSED",
    "PRE-TITLE 27 CAI - OPEN/WITH MONITORING": "OPEN_OTHER",
    "RECEIVED": "OTHER_STATUS",
    "REVIEW COMPLETE - APPROVED": "OTHER_STATUS",
    "REVIEW COMPLETE - DENIED": "OTHER_STATUS",
    "SAFE SUCTION PIPING VERIFIED BY CUPA": "OTHER_STATUS",
    "SWT-CONFIRMED PLAN": "OTHER_STATUS",
    "SWT-NO PLAN RETURNED": "OTHER_STATUS",
    "TRANSFERRED TO OTHER AGENCY": "OPEN_OTHER",
    "UNDER REVIEW": "OTHER_STATUS",
    "UNKNOWN": "OTHER_STATUS",
    "USTS CLOSED OR REMOVED HISTORICALLY": "OTHER_STATUS",
    "USTS PERMANENTLY CLOSED - REPORT PENDING": "OTHER_STATUS",
    "USTS PERMANENTLY CLOSED - REPORT RECEIVED": "OTHER_STATUS",
}

blank = [k for k, v in STATUS_GROUPING.items() if not v]
if blank:
    raise ValueError(f"{len(blank)} statuses left blank: {blank}")

unmapped = sorted(set(hist["STATUS_NORM"]) - set(STATUS_GROUPING))
if unmapped:
    raise KeyError(f"{len(unmapped)} unmapped statuses: {unmapped[:20]}")

hist["BUCKET"] = hist["STATUS_NORM"].map(STATUS_GROUPING)
print(hist["BUCKET"].value_counts())


# Block 8: Join events to site attributes
MAX_ORPHANS = 10  # TODO (Syon): This is so that a few orphan events don't break the whole pipeline. We should investigate why they exist and fix the root cause.

SITE_ATTRS = [
    "GLOBAL_ID", "BUSINESS_NAME", "CITY", "COUNTY_CLEAN",
    "CASE_TYPE", "LEAD_AGENCY", "LATITUDE", "LONGITUDE",
    "STATUS_NORM", "STATUS_DATE",
]

site_slim = sites[SITE_ATTRS].rename(
    columns={
        "STATUS_NORM": "STATUS_CURRENT",
        "STATUS_DATE": "STATUS_DATE_CURRENT",
    }
)

events = (
    hist.rename(
        columns={
            "STATUS": "STATUS_AT_EVENT_RAW",
            "STATUS_NORM": "STATUS_AT_EVENT",
            "STATUS_DATE": "EVENT_DATE",
        }
    )
    .merge(
        site_slim,
        on="GLOBAL_ID",
        how="left",
        validate="many_to_one",
        indicator=True,
    )
)

orphan_mask = events["_merge"] == "left_only"
n_unmatched = int(orphan_mask.sum())

if n_unmatched > MAX_ORPHANS:
    raise ValueError(
        f"{n_unmatched} events have no matching site (limit {MAX_ORPHANS}); "
        "sites.txt may be truncated or malformed"
    )

if n_unmatched:
    orphan_ids = sorted(events.loc[orphan_mask, "GLOBAL_ID"].unique())
    print(f"dropping {n_unmatched} orphan events: {orphan_ids}")

events = events.loc[~orphan_mask].drop(columns="_merge")

expected = len(hist) - n_unmatched
assert len(events) == expected, f"row count changed: expected {expected:,}, got {len(events):,}"
print(f"events: {len(events):,} rows, {len(events.columns)} cols")
print(f"unmatched GLOBAL_ID (dropped): {n_unmatched}")
print(events["BUCKET"].value_counts())


# %%
# Block 9: Write out processed data and manifest
sites.to_parquet(PROC / "sites.parquet", index=False)
events.to_parquet(PROC / "events.parquet", index=False)

cleanup = events["CASE_TYPE"].isin(["LUST Cleanup Site", "Cleanup Program Site"])
new_by_month = (
    events.loc[cleanup & (events["BUCKET"] == "NEW_CASE"), "EVENT_DATE"]
    .dt.to_period("M")
    .value_counts()
    .sort_index()
    .tail(13)
)

manifest = {
    "snapshot": SNAPSHOT,
    "generated_at": pd.Timestamp.now().isoformat(),
    "sites_rows": int(len(sites)),
    "events_rows": int(len(events)),
    "events_dropped_bad_date": n_bad_date,
    "events_dropped_orphan": n_unmatched,
    "max_status_date": str(events["EVENT_DATE"].max().date()),
    "distinct_statuses": int(events["STATUS_AT_EVENT"].nunique()),
    "counties": int(sites["COUNTY_CLEAN"].nunique()),
    "new_cases_by_month": {str(k): int(v) for k, v in new_by_month.items()},
}
(PROC / "manifest.json").write_text(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))

# %%
# June/July Counts
cleanup = events["CASE_TYPE"].isin(["LUST Cleanup Site", "Cleanup Program Site"])
new_by_month = (
    events.loc[cleanup & (events["BUCKET"] == "NEW_CASE")]
    .groupby(events["EVENT_DATE"].dt.to_period("M"))
    .size()
    .tail(13)
)
manifest["new_cases_by_month"] = {str(k): int(v) for k, v in new_by_month.items()}

