# %%
from pathlib import Path
import pandas as pd

try:
    ROOT = Path(__file__).resolve().parents[1]
except NameError:          # running as interactive cells, not as a script
    ROOT = Path.cwd()

RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
SITE_FILE = RAW / "geotracker_sites_2026-08-03.csv"

sites = pd.read_csv(
    SITE_FILE,
    low_memory=False,
    encoding="cp1252",
    encoding_errors="replace",
)
sites.columns = [c.strip().upper().replace(" ", "_") for c in sites.columns]
print(sites.shape)
print(list(sites.columns))

# %%
# Encoding check. cp1252 + replace turns undecodable bytes into U+FFFD, which is
# countable. A handful is fine; hundreds means the encoding guess is wrong.
if "BUSINESS_NAME" in sites.columns:
    bad_chars = sites["BUSINESS_NAME"].astype(str).str.count("\ufffd").sum()
    print(f"Replacement characters in BUSINESS_NAME: {bad_chars}")
    print(
        sites.loc[
            sites["BUSINESS_NAME"].astype(str).str.contains("\ufffd", na=False),
            "BUSINESS_NAME",
        ].head(10).tolist()
    )

# %%
# Normalize county once. Every downstream filter uses COUNTY_CLEAN, never COUNTY.
sites["COUNTY_CLEAN"] = sites["COUNTY"].str.strip().str.upper()
print(f"Distinct county values: {sites['COUNTY_CLEAN'].nunique()}")
print(sorted(sites["COUNTY_CLEAN"].dropna().unique())[:60])

# %%
# Dates: coerce, then report nulls. CLAUDE.md requires the null count.
# STATUS_DATE max is the freshness test on this snapshot.
DATE_COLS = ["STATUS_DATE", "BEGIN_DATE", "LEAK_REPORTED_DATE", "NO_FURTHER_ACTION_DATE"]
for col in DATE_COLS:
    if col in sites.columns:
        sites[col] = pd.to_datetime(sites[col], errors="coerce")
        print(
            f"{col}: {sites[col].isna().sum():,} null of {len(sites):,} "
            f"({sites[col].isna().mean():.1%}), max {sites[col].max()}"
        )

# %%
# Coordinates: force numeric, then bounding-box check. A null count alone misses
# empty strings, 0/0 pairs, and transposed lat/long.
for col in ["LATITUDE", "LONGITUDE"]:
    sites[col] = pd.to_numeric(sites[col], errors="coerce")

in_ca = sites["LATITUDE"].between(32, 42) & sites["LONGITUDE"].between(-125, -114)
print(f"Null coordinates:        {sites[['LATITUDE','LONGITUDE']].isna().any(axis=1).sum():,}")
print(f"Outside CA bounding box: {(~in_ca).sum():,} of {len(sites):,}")
if "COORDINATE_SOURCE" in sites.columns:
    print(sites["COORDINATE_SOURCE"].value_counts(dropna=False).head(10))

# %%
sac = sites[sites["COUNTY_CLEAN"] == "SACRAMENTO"].copy()
print(f"Sacramento rows:    {len(sac):,}")
print(f"Distinct GLOBAL_ID: {sac['GLOBAL_ID'].nunique():,}")
print(f"GLOBAL_ID unique?   {sac['GLOBAL_ID'].is_unique}")

dupes = sac[sac["GLOBAL_ID"].duplicated(keep=False)].sort_values("GLOBAL_ID")
print(f"Duplicate rows: {len(dupes)}")
print(dupes[["GLOBAL_ID", "CASE_TYPE", "STATUS", "BUSINESS_NAME"]].head(20))

# %%
# CHECK 3'S ANSWER: the exact status label strings. Copy this output into docs/.
print(sac["CASE_TYPE"].value_counts(dropna=False))
print()
print(sac["STATUS"].value_counts(dropna=False))

# %%
# Full status breakdown for the two case types Stratus works. Keep every label
# separate; "Open - Inactive" is not interchangeable with "Open - Remediation".
TARGET_TYPES = ["LUST Cleanup Site", "Cleanup Program Site"]

ct = pd.crosstab(sac["CASE_TYPE"], sac["STATUS"])
print(ct.reindex(TARGET_TYPES).T)

open_cols = [c for c in ct.columns if str(c).strip().upper().startswith("OPEN")]
print("\nOpen columns detected:", open_cols)
print("\nOpen totals (rollup):")
print(ct.reindex(TARGET_TYPES)[open_cols].sum(axis=1))

# %%
# Statewide open cleanup cases by county, for the scope decision.
cleanup = sites[sites["CASE_TYPE"].isin(TARGET_TYPES)]
is_open = cleanup["STATUS"].str.strip().str.upper().str.startswith("OPEN", na=False)
open_only = cleanup[is_open]

by_county = pd.crosstab(open_only["COUNTY_CLEAN"], open_only["CASE_TYPE"])
print(by_county.sort_values("LUST Cleanup Site", ascending=False).head(15))

# %%
NEARBY = ["SACRAMENTO", "PLACER", "EL DORADO", "YOLO", "SAN JOAQUIN",
          "SOLANO", "SUTTER", "AMADOR"]
print(by_county.reindex(NEARBY))

# %%
# EDF coverage. Set comparison only, no join.
# Gives the memo caveat number and the orphaned-site count.
submittals = PROC / "sac_submittals.csv"
if submittals.exists():
    edf_ids = set(pd.read_csv(submittals, usecols=["GLOBAL_ID"])["GLOBAL_ID"])
    site_ids = set(sac["GLOBAL_ID"])

    print(f"Sacramento sites in county list: {len(site_ids):,}")
    print(f"Sacramento sites with EDF data:  {len(edf_ids):,}")
    print(f"EDF coverage of county list:     {len(edf_ids & site_ids) / len(site_ids):.1%}")
    print(f"In EDF but NOT in site list:     {len(edf_ids - site_ids):,}  <- should be 0")

    sac_open = sac[sac["STATUS"].str.strip().str.upper().str.startswith("OPEN", na=False)]
    sac_open_lust = sac_open[sac_open["CASE_TYPE"] == "LUST Cleanup Site"]
    orphans = set(sac_open_lust["GLOBAL_ID"]) - edf_ids
    print(f"Open LUST with no EDF submittal: {len(orphans):,} of {len(sac_open_lust):,}")
else:
    print(f"{submittals} not built yet, skipping coverage check")

# %%
PROC.mkdir(parents=True, exist_ok=True)
cleanup_sites = sites[sites["CASE_TYPE"].isin(TARGET_TYPES)].copy()
cleanup_sites.to_csv(PROC / "cleanup_sites.csv", index=False)
print(
    f"wrote {len(cleanup_sites):,} rows, "
    f"{cleanup_sites['COUNTY_CLEAN'].nunique()} counties -> {PROC / 'cleanup_sites.csv'}"
)

# %%
out = ROOT / "docs" / "geotracker_value_lists.md"
out.parent.mkdir(exist_ok=True)

with open(out, "w") as f:
    f.write("# GeoTracker site list value lists\n\n")
    f.write("Source: data/raw/geotracker_sites_2026-08-03.csv (downloaded 2026-08-03)\n\n")
    f.write("## CASE_TYPE\n\n```\n")
    f.write(sites["CASE_TYPE"].value_counts().to_string())
    f.write("\n```\n\n## STATUS\n\n```\n")
    f.write(sites["STATUS"].value_counts().to_string())
    f.write("\n```\n")

print(out)

# %%
sd = sites["STATUS_DATE"]
legit = sd[(sd >= "1980-01-01") & (sd <= pd.Timestamp.today())]
print(f"future-dated: {(sd > pd.Timestamp.today()).sum():,}")
print(f"max legit STATUS_DATE: {legit.max()}")
print(legit.dt.to_period("M").value_counts().sort_index().tail(12))
# %%
