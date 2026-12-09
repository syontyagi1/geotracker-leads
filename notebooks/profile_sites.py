# %%
# =============================================================================
# profile_sites.py — data quality profile of sites.txt
#
# Purpose: verify assumptions about the statewide GeoTracker sites table before
# building the dashboard's map layers. Findings that hold get promoted to
# src/normalize.py; this file stays exploratory.
#
# Run: open in VS Code, kernel = .venv, execute cells top to bottom.
# =============================================================================

from pathlib import Path
import pandas as pd

ROOT = Path.home() / "Projects" / "geotracker-leads"
SNAPSHOT = "2026-08-12"
RAW = ROOT / "data" / "raw" / "snapshots" / SNAPSHOT

# encoding_errors="replace" because sites.txt contains byte 0x81, which is
# undefined in cp1252 and raises UnicodeDecodeError. Damage is confined to
# SITE_HISTORY free text (see cell 4). dtype=str stops pandas guessing types
# across 47 columns of dirty government data; coerce only what's needed.
sites = pd.read_csv(
    RAW / "sites.txt",
    sep="\t",
    encoding="cp1252",
    encoding_errors="replace",
    dtype=str,
    low_memory=False,
)
print(sites.shape)  # expect (89299, 47)


# %%
# -----------------------------------------------------------------------------
# 1. Vocabulary — what values actually appear in the filter columns
# -----------------------------------------------------------------------------
pd.set_option("display.max_rows", 200)

for col in ["CASE_TYPE", "STATUS", "COORDINATE_SOURCE", "CLAIM_STATUS"]:
    print(f"\n--- {col} ---")
    print(sites[col].value_counts(dropna=False))

# NOTE: CLAIM_STATUS is multi-valued. A site with three UST Cleanup Fund claims
# renders as "Ineligible, Active, Pending" in one cell. Never test with
# == "Active"; use .str.contains("Active") and decide what mixed means.


# %%
# -----------------------------------------------------------------------------
# 2. Key uniqueness — CLAUDE.md treats GLOBAL_ID as the site key
# -----------------------------------------------------------------------------
print(sites["GLOBAL_ID"].duplicated().sum(), "duplicate GLOBAL_IDs")  # expect 0


# %%
# -----------------------------------------------------------------------------
# 3. Coordinate quality — gates whether the map can render from this file alone
# -----------------------------------------------------------------------------
lat = pd.to_numeric(sites["LATITUDE"], errors="coerce")
lon = pd.to_numeric(sites["LONGITUDE"], errors="coerce")

print(lat.isna().sum(), "unparseable LATITUDE")   # 858, under 1%
print(lon.isna().sum(), "unparseable LONGITUDE")  # 858

# Bounding box for California. Geocoders fail silently; a single stray point
# blows out the map's initial zoom.
in_ca = lat.between(32.5, 42.1) & lon.between(-124.5, -114.1)
print((~in_ca).sum(), "rows outside CA bounds (includes nulls)")

# Six rows have parseable coordinates that land outside CA: Brazil, Buffalo,
# Nebraska, the Pacific, one truncated to .003433, one at longitude -225 which
# is not a valid coordinate. Exclude from the map, keep in county counts,
# log the IDs so the exclusion is documented rather than silent.
bad_coords = sites.loc[~in_ca & lat.notna(), ["GLOBAL_ID", "BUSINESS_NAME", "COUNTY", "LATITUDE", "LONGITUDE"]]
print(bad_coords)


# %%
# -----------------------------------------------------------------------------
# 4. Encoding damage — how much the "replace" on load actually cost
# -----------------------------------------------------------------------------
hits = sites.apply(lambda c: c.str.contains("\ufffd", na=False).sum())
print(hits[hits > 0])

# 26 rows, SITE_HISTORY only. Free text, not a key or a group-by column.
# Acceptable. If this ever appears in BUSINESS_NAME, CITY, or COUNTY,
# stop and inspect the rows.


# %%
# -----------------------------------------------------------------------------
# 5. Status normalization
#
# GeoTracker mixes en-dashes and hyphens in status strings. "Open – Reopen Case"
# uses U+2013 and silently failed an exact-match filter, dropping a real site
# (SLT5FR941134, K & D SALVAGE, Kern). normalize.py already handles this for
# status_history.txt; sites.txt needs the same treatment.
#
# Both sides escaped so no editor can autocorrect the replacement.
# -----------------------------------------------------------------------------
def clean_status(s):
    return s.str.replace("\u2013", "\u002d", regex=False).str.strip()


sites["STATUS_CLEAN"] = clean_status(sites["STATUS"])

print(repr(sites.loc[14344, "STATUS_CLEAN"]))  # expect 'Open - Reopen Case'

# Is the en-dash problem wider than STATUS? If CASE_TYPE or COUNTY appear here,
# every isin() filter and county group-by has the same silent-drop bug.
dash = sites.apply(lambda c: c.str.contains("\u2013", na=False).sum())
print(dash[dash > 0])


# %%
# -----------------------------------------------------------------------------
# 6. Scope definition
#
# Explicit lists, not .str.startswith("Open"). startswith swept in
# "* Open - Sampling Point" (wrong case type) and would break silently when
# GeoTracker adds a status. These lists fail loudly instead.
#
# Promote both constants to src/normalize.py once confirmed. weekly_report.py
# and build_site.py must import them, not redefine them.
# -----------------------------------------------------------------------------
STRATUS_TYPES = ["LUST Cleanup Site", "Cleanup Program Site"]

OPEN_STATUSES = [
    "Open - Site Assessment",
    "Open - Remediation",
    "Open - Inactive",
    "Open",
    "Open - Verification Monitoring",
    "Open - Assessment & Interim Remedial Action",
    "Open - Active",
    "Open - Eligible for Closure",
    "Open - Long Term Management",
    "Open - Closed/with Monitoring",
    "Open - Need Additional Information",
    "Open - Closing/with Monitoring",
    "Open - Referred",
    "Open - Proposed",
    "Open - Operating",
    "Open - Reopen Case",     # event string leaked into current status
    "Open - Case Begin Date",  # same
]

scoped = sites[
    sites["CASE_TYPE"].isin(STRATUS_TYPES)
    & sites["STATUS_CLEAN"].isin(OPEN_STATUSES)
].copy()

print(len(scoped), "open LUST + Cleanup Program sites statewide")  # expect 6442
print(scoped["COUNTY"].value_counts().head(20))  # Kern should read 69

# 6,442 features is roughly 2-3MB of GeoJSON. Single statewide file, no
# per-county splitting, no lazy loading. Sacramento at 511 reconciles exactly
# against the 24 LUST + ~487 Cleanup Program counted weeks ago by a different
# method — independent confirmation the pipeline is correct.


# %%
# -----------------------------------------------------------------------------
# 7. Activity grouping
#
# Derived from STATUS alone: no EDF data, no LOGCODE validation, no 30%
# coverage caveat. Does the job the heat map was meant to do on evidence that
# supports it.
#
# UNVERIFIED: these groupings are inference from status names. Confirm with
# the owner what "Open - Inactive" and "Open - Referred" mean operationally before
# presenting DORMANT as a lead pool. "Referred" may mean handed to another
# agency, which is closer to closed than dormant.
# -----------------------------------------------------------------------------
STATUS_ACTIVITY = {
    # No one is working these. The lead pool.
    "Open - Inactive": "DORMANT",
    "Open - Need Additional Information": "DORMANT",
    "Open - Referred": "DORMANT",
    # Work restarted. Distinct commercial situation: prior consultant may not
    # be picking it back up.
    "Open - Reopen Case": "REOPENED",
    # Someone is being paid. Useful for competitor mapping, not outreach.
    "Open - Site Assessment": "ACTIVE",
    "Open - Remediation": "ACTIVE",
    "Open - Assessment & Interim Remedial Action": "ACTIVE",
    "Open - Verification Monitoring": "ACTIVE",
    "Open - Active": "ACTIVE",
    "Open - Operating": "ACTIVE",
    "Open - Case Begin Date": "ACTIVE",
    # Winding down. Low value either way.
    "Open - Eligible for Closure": "CLOSING",
    "Open - Closed/with Monitoring": "CLOSING",
    "Open - Closing/with Monitoring": "CLOSING",
    "Open - Long Term Management": "CLOSING",
    # Not a live case yet.
    "Open - Proposed": "PRE_CASE",
    # 998 rows that tell us nothing. Named for what we don't know rather than
    # guessed into a bucket.
    "Open": "UNSPECIFIED",
}

scoped["ACTIVITY"] = scoped["STATUS_CLEAN"].map(STATUS_ACTIVITY)

print(scoped["ACTIVITY"].isna().sum(), "unmapped statuses")  # expect 0
print(scoped["ACTIVITY"].value_counts(dropna=False))

print("\n--- DORMANT by county ---")
print(scoped.loc[scoped["ACTIVITY"] == "DORMANT", "COUNTY"].value_counts().head(15))


# %%
# -----------------------------------------------------------------------------
# 8. Coordinate precision within scope
#
# Zip-code and street-match geocodes pin sites to centroids. On a map they
# stack into clusters where nothing exists — an error the owner will spot in one
# glance and one that costs credibility.
# -----------------------------------------------------------------------------
LOW_PRECISION = [
    "* Historical Geocode - Zip Code Match",
    "* Historical Geocode - Street Match",
    "* Historical Geocode - Approximate Match",
]

print(scoped["COORDINATE_SOURCE"].value_counts(dropna=False))
print(
    scoped["COORDINATE_SOURCE"].isin(LOW_PRECISION).sum(),
    "low-precision geocodes in scope",
)
print(scoped["LATITUDE"].isna().sum(), "sites in scope with no coordinates")

# Decision if the low-precision count is material: exclude, or render with a
# distinct marker and a tooltip stating the coordinate is approximate.


# %%
print(sites.loc[sites["STATUS_CLEAN"] == "Open", "CASE_TYPE"].value_counts())


# %%
# -----------------------------------------------------------------------------
# 9. Open questions
#
# - The "*" prefix appears on case types (* Cannabis Program Site), coordinate
#   sources, and contaminants. Best guess is "outside the current published
#   valid-value list" but that is a guess. Check readme.txt in the snapshot
#   folder (2KB) and the EDF data dictionary in docs/.
# - DISADVANTAGED_COMMUNITY was empty in every sampled row. Confirm whether it
#   is populated at all before relying on it.
# - CALENVIROSCREEN scores are binned strings ("31-35%", "1-5% (lowest scores)",
#   "NA", blank). Parse to numeric midpoint or ordinal before sorting or
#   coloring by them.
# - BEGIN_DATE and LEAK_REPORTED_DATE can differ by over a decade on the same
#   site. Decide which defines "case age" and write the choice down.
# - sites.txt STATUS and status_history.txt status use different vocabularies.
#   The 74-entry bucket map in normalize.py belongs to the history file only.
#   Keep the two mappings separate and note this in CLAUDE.md.
# -----------------------------------------------------------------------------