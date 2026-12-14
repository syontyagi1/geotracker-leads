# CLAUDE.md

## What this is

Two business-development deliverables for Stratus Engineering Associates, a
small California environmental consulting firm doing groundwater and soil
remediation at gas stations and dry cleaners. Both run on public California
Water Board GeoTracker data. The owner owns the firm and is the end user. The PM is
a project manager and the field/technical sanity check.

**Track A — Weekly site monitor.** An automated email to the owner every week
listing cleanup cases that newly opened or reopened anywhere in California.
Status: normalize step complete, reporting step drafted. Paused until the
website ships.

**Track B — Competitor market share map.** A short memo and map showing which
consulting firms hold which cleanup sites by county. Status: blocked on a
validation check.

The August 31 portfolio writeup covers both, including the scope pivot
described below. That writeup is a deliverable, not an afterthought.

## Current goal: new-sites dashboard (started 2026-12-13)

A second, separate website at `/geotracker-leads/dashboard/`. It opens on newly
added cleanup cases; older cases are reached by search. **The county browser
below stays online and its page files do not change.** It shows the design process.

**What counts as new (decided 2026-12-13).** The first day a case is an active
cleanup case, unless it was already open under another program. The home page
shows 30 days, "show more" goes to 90. Numbers and reasoning are in
`docs/build_log.md`.

**Data flow.** `normalize.py` -> `export_web.py` -> `src/export_dashboard.py` ->
`web/dashboard/data/new_sites.json` (the page reads it) and `seen.json` (the next
run reads it). The first run started from `src/first_seen_seed.csv`. Each later run
downloads `seen.json` from the live site. If the dashboard export fails, its last
data stays up, the county browser still updates, and the run is marked failed.

**Flow on the page.** Counts by case type -> filter by county (only counties with
new sites) -> site details -> GeoTracker profile. No map in the first version.
From 1024px wide, the list and details sit side by side.

**Files, and only these:** `src/export_dashboard.py`, `src/first_seen_seed.csv`,
`web/dashboard/index.html`, `app.js`, `style.css`, plus edits to `nightly.yml`.

**Status (2026-12-13).** All four steps done. Live at
https://syontyagi1.github.io/geotracker-leads/dashboard/ after a manual run, and
passed on Syon's iPhone. Not yet done:
- First scheduled run of the new job, due Mon Dec 14. Don't change `nightly.yml`
  before it passes.
- Owner's phone check, and asking what they need to know to decide whether to call.
- Snapshot dates are in UTC, so runs after 4pm Pacific show the next day's date.
  Switch to California dates after the scheduled run passes.

## Previous goal: Stratus county site browser (due Mon Dec 14, 2026)

Built and live; see Status below for what remains. Tracks A and B are paused; their
sections stay as context, not as a to-do list.

**What it is.** A static website on GitHub Pages where the owner picks a California
county and sees the currently active LUST and Cleanup Program cases there. It
must work on a phone.

**Per site:** business name (coalesce null to street address, then
`GLOBAL_ID`), address, city, case type, current status, status date, link to
the GeoTracker profile page. Badge cases opened or reopened within 90 days of
the snapshot date, showing the event date, using the same event labels Track A
uses. (The original spec said 30 days; changed 2026-12-09 because entries are
backdated and 30 days gave 1 badge statewide. See `docs/build_log.md`.)

**Data flow.** GeoTracker has no live API, so GitHub Actions is the refresh
mechanism: nightly job downloads the zip -> `src/normalize.py` ->
`src/export_web.py` -> `web/data/sites.json` -> deploys `web/` straight to
Pages. The download step runs on a **self-hosted runner on Syon's Mac**,
because Cloudflare blocks GitHub's cloud runners (see Data source). Build and
deploy run on GitHub-hosted runners.

- One `sites.json`, active cases only (6,450 rows on 2026-12-09), filtered by
  county in the browser. No per-county files.
- Generated data is never committed. It exists only in the Actions run and the
  deployed site.
- Frontend is plain HTML/CSS/JS, no framework, no build step. Leaflet map only
  if everything else is done.

**Design.** Clean and minimal, in the spirit of Apple's own interfaces: calm,
spacious, content first. Take the principles, not the brand: no Apple logos,
product imagery, or marketing copy.

- Type: system font stack (`-apple-system, BlinkMacSystemFont, "Segoe UI",
  Roboto, sans-serif`). Clear hierarchy from size and weight, not color. Large
  page title, quiet secondary text.
- Color: near-white background, near-black text, grays for secondary info, one
  accent color used only for interactive elements and the new/reopened badge.
  Support dark mode via `prefers-color-scheme`.
- Layout: generous whitespace, single centered column with a max width, mobile
  first. On phones each site is a card; on wide screens a clean table is fine.
- Controls: county picker and search at the top in a sticky header with a
  subtle translucent blur. Rounded corners, soft shadows or hairline borders,
  never heavy outlines.
- Motion: minimal. Short fades or transitions only, and respect
  `prefers-reduced-motion`.
- Accessibility: readable contrast in both modes, visible focus states, tap
  targets at least 44px.
- Restraint: no icons for decoration, no gradients, no charts unless asked.
  If an element does not help the owner find a site, cut it.

Function first, polish second: the page must load real data and filter by
county before any styling pass. All styling in `web/style.css`.

**New files, and only these:** `src/export_web.py`, `web/index.html`,
`web/app.js`, `web/style.css`, `.github/workflows/nightly.yml`, and
`docs/build_log.md` (decision log, approved 2026-12-09). Ask before adding
anything else.

**Who writes what.** This week the point is to show the AI-assisted workflow,
so Claude writes the export plumbing, frontend and workflow. Syon decides and
writes the comments for two things he must defend: the definition of "active
case" and the badge window. Surface those as explicit decision points, do not
bury them. Decided 2026-12-09: active = current `STATUS_NORM` starts with
`OPEN`; badge window = 90 days.

**Build process.** One file per step, then stop so Syon can run it; commit
only after it passes. Each decision goes in `docs/build_log.md`.

**Out of scope this week:** competitor/LOGCODE data (Track B), lead scoring of
any kind, email sending, closed cases.

**Done means:** The owner opens a URL on her phone, picks a county, sees current
open cases, and the data is no more than a day old without anyone touching it.

**Status (2026-12-09).** Live at https://syontyagi1.github.io/geotracker-leads/
after the first green nightly run (6,450 sites, 58 counties, 31 badges). Not
yet done: first unattended scheduled run, owner check on her phone, profile
link checked by hand, Water Board allowlist request. Freshness depends on the
Mac being awake within 24 h of 14:00 UTC; that is a stopgap, not the system.

## Project history, so it is not relitigated

This began as a ranked lead-scoring list of Sacramento County LUST sites. That
premise was killed by three findings: Sacramento has only 24 open LUST cases
(88 across eight counties), roughly 90% of open LUST sites have contractor
submittals within 24 months, and the owner confirmed the firm gets work through
referrals rather than cold outreach. A ranked list of 24 mostly-staffed sites
is not a product.

**Do not rebuild the ranked lead list or propose a scoring rubric.** The pivot
away from it is the portfolio narrative.

## Layout

```
data/raw/snapshots/YYYY-MM-DD/   unzipped GeoTracker export. Write-once.
data/processed/YYYY-MM-DD/       sites.parquet, events.parquet, manifest.json
docs/                            value lists, data dictionary, agency PDFs
notebooks/                       exploration only, disposable
src/                             scripts that run end to end
output/                          memo, map, xlsx
```

`data/`, `output/` and `web/data/` are gitignored, with no exceptions. The
original plan to commit `data/processed/*/manifest.json` for stale-fetch
detection was dropped: the nightly workflow instead fails if the zip's
`Last-Modified` is over 48 h old, and refuses to deploy data whose
`max_status_date` is older than the live site's.

## Environment

Python 3.14.6, pandas, pyarrow, openpyxl, requests. folium if a map is needed.
Ask before adding anything else.

`.venv` at project root. Open VS Code at the project root, not a subdirectory.
The Jupyter kernel defaults to system Python and must be pointed at `.venv`;
installing a package in the terminal does not make it visible to a notebook
running on the wrong kernel.

Build interactively in `# %%` cells, then prove it with a clean terminal run
from a fresh kernel. Cells alone do not prove a script runs; a terminal run
alone leaves nothing to inspect. Both, at different times.

Re-running a cell after a kernel restart without running the cells above it is
the most common failure. Use "Run Above." Retyping a terminal command is safer
than up-arrowing an old one after the filesystem has changed.

## Data source

**Primary: statewide GeoTracker Sites download.** One zip, ~36 MB, rebuilt
nightly around 12:15 UTC, static URL, no auth:

```
https://geotracker.waterboards.ca.gov/data_download/GeoTrackerDownload.zip
```

**The whole host is behind Cloudflare** (verified 2026-12-09). From a home
connection the zip downloads normally. From GitHub's cloud runners it returns
HTTP 403 with `cf-mitigated: challenge` ("Just a moment..."), so the download
must run on a self-hosted runner on an ordinary connection. A rented cloud
server would likely get the same challenge. Do not try to get past the
challenge with browser-like headers; the fix is an allowlist from the Water
Board or an always-on machine. Profile pages (`profile_report`) also challenge
scripts, but a real browser passes.

Contains four tab-delimited files linked on `GLOBAL_ID`:

| file | rows (2026-08-10) | fields | notes |
|---|---|---|---|
| `sites.txt` | 89,297 | 47 | cp1252 encoding, quotes in free text, `SITE_HISTORY` is most of the volume |
| `status_history.txt` | 322,839 | 3 | GLOBAL_ID, STATUS, STATUS_DATE. The monitor runs on this. |
| `regulatory_activities.txt` | 1,529,240 | 4 | GLOBAL_ID, ACTION_TYPE, DATE, ACTION |
| `contacts.txt` | 98,182 | 7 | regulatory contacts, i.e. agency caseworkers, not responsible parties |

`readme.txt` in the zip is dated 2008 and has no field definitions. The header
row is the data dictionary.

**Fallbacks and dead ends, recorded so they are not retried.** The
`gispublic.waterboards.ca.gov` ArcGIS feature service `geotracker_sites_download/
FeatureServer/371` has the right schema but its data stops in early 2023.
Verified stale, do not use. The data.ca.gov "GeoTracker Sites" CSV was last
refreshed 04/08/21. Per-county downloads at `data_download_by_county` still work
and remain the fallback if the statewide zip changes, but they are on the same
Cloudflare-fronted host. EDF archives live at
`documents.geotracker.waterboards.ca.gov`, which was a static host that
bypassed the bot detection on the `.asp` layer (not re-checked since the
Cloudflare finding).

## Data quality, established

Anything below was verified against the actual files on 2026-08-10. Re-verify
when the schema changes, not before.

- `GLOBAL_ID` is unique in `sites.txt`. On 2026-08-10 every history ID
  resolved to a site; on 2026-12-09 one did not (`T10000025566`, closed 1997).
  `normalize.py` now drops up to `MAX_ORPHANS = 10` orphan events with a count
  in the manifest and raises above that.
- Dates are endemic garbage: values from year 1926 to 5417. Parse with
  `errors="coerce"`, bound at 1940 and snapshot date + 7 (not today + 7, so
  reprocessing an old snapshot gives the same answer). A 1940 floor is deliberate;
  legitimate mid-century tank installation dates go back to at least 1951 and
  a 1970 floor silently deleted 569 real records.
- `sites.txt` is cp1252, the other three are ASCII. All four need
  `quoting=csv.QUOTE_NONE` because free-text fields contain quote characters.
- Status labels use an en dash, not a hyphen, and some carry a leading
  asterisk. Normalize before matching or every string comparison silently fails.
- 74 distinct status values. The full list with counts is in
  `docs/status_values_2026-08-10.txt`.
- `STATUS_DATE` is when a status took effect, not when it was keyed in. There
  is no entry-date column. Backdated entries are therefore invisible to a
  date-window filter, which is why snapshots are still taken weekly.
- **Backdating is confirmed** (2026-12-09 vs 2026-08-10 snapshots): June 2026
  new cases rose from 7 to 13, July from 8 to 10. The most recent one to two
  months are always undercounted.
- 20 active cases on 2026-12-09 had a null `COUNTY`, all opened since Sep
  2025. `export_web.py` fills them from `CITY` using the county most other
  sites in that city have (95% agreement required).

## Track A — Weekly monitor

### Architecture

Fetch (one curl) → unzip to dated snapshot → `src/normalize.py` → 
`src/weekly_report.py` → email → GitHub Actions on a weekly cron.

Because `status_history.txt` labels events explicitly (`Open – Case Begin Date`,
`Open – Reopen Case`), the monitor does not depend on diffing two snapshots. It
produced real output on first run. Snapshots are still taken weekly as a
backstop against backdated entries and as an audit trail.

### `src/normalize.py` — complete

Runs end to end: `python src/normalize.py --snapshot YYYY-MM-DD`. Nine blocks:
paths, guarded reader, column subset, key checks, date parsing, status
normalization, bucket mapping, join, write.

Design rule: **raise on anything meaning the input is not what was assumed
(row-count mismatch, duplicate key, unmapped status, unmatched merge). Print a
count on anything that is a normal property of messy data (null dates, null
business names, out-of-range dates).** A monitor that goes blind without saying
so is worse than one that breaks.

Writes `sites.parquet`, `events.parquet`, and `manifest.json`. The manifest
records row counts, dropped bad-date and orphan events, `max_status_date`, and
new cases by month. The intended week-over-week comparison (abort if
`max_status_date` has not advanced) is **not implemented in normalize.py**;
the weekly report will need it, since a quiet week can be a broken download.

Five status buckets: `NEW_CASE`, `REOPEN`, `CLOSED`, `OPEN_OTHER`,
`OTHER_STATUS`. Buckets are a property of the status string. Program membership
is a property of `CASE_TYPE` and is filtered separately at query time.

### Volumes, verified

Filtered to LUST Cleanup Site plus Cleanup Program Site:

- New case openings: 7–24 per month, averaging ~14. Three to four a week
  statewide. This matches the PM's independent estimate of 4–6/week.
- Reopens: 19 in the trailing twelve months. One or two a month.

Unfiltered, all program types, the opening rate is 110–130/month. That number
is cannabis sites, NPDES permits, UIC wells, and dairies. **Never quote a rate
without stating the case-type filter.**

June 2026 (7) and July 2026 (8) looked like half the trailing average in the
August snapshot. **Resolved 2026-12-09: entry lag.** The December snapshot
shows June 13 and July 10. A seven-day window systematically misses cases.

### Next: `src/weekly_report.py`

Four decisions, all with consequences:

1. **Window width.** Seven days is the obvious choice and misses backdated
   entries. Fourteen to thirty days with deduplication against what was already
   sent is the hedge. The June/July question is now answered (entries are
   backdated), so seven days is ruled out.
2. **Buckets.** `NEW_CASE` and `REOPEN` for v1. `CLOSED` on a Stratus-held site
   is interesting for a different reason and needs Track B first.
3. **Case types.** LUST Cleanup Site and Cleanup Program Site.
4. **County ordering.** Stratus's working counties at the top, everything else
   below. **The county list has to come from the owner.**

Because the volume is 3–4 rows a week, do not geographically filter. The owner can
absorb the whole state, and a site in a county he does not currently work is
exactly the thing he cannot get by asking around.

Suppress the send when the result set is empty. Run it to your own address for
two weeks before adding the owner. Four sites have a null `BUSINESS_NAME`; coalesce
to street address, then `GLOBAL_ID`, so no row renders blank.

Schedule on GitHub Actions, not local cron. A laptop asleep at 6am is not a
system, and a public workflow that runs without you is the part of this project
that beats the memo in an interview. SMTP credentials go in repo secrets, never
in the repo. The download step cannot run on GitHub-hosted runners (Cloudflare,
see Data source); reuse the site browser's self-hosted fetch job.

## Track B — Competitor market share

### Method

LOGCODE in EDF submittals identifies the consultant of record. The PM confirmed
this, and the owner confirmed SECP is Stratus. Site tenure is assigned to whoever
filed the most recent submittal; share is a count of sites held. Counting every
firm that ever touched a site inflates everyone and credits a firm that
submitted once in 2009.

LOGCODE-to-firm lookup: `https://geotracker.waterboards.ca.gov/searchvvl.asp?cmd=search2&table_name=EDFVVL`.
The page blocks automated fetches. Download once by hand into `docs/`.

### Blocking check

The owner's confirmation covers SECP only. **Competitor LOGCODEs are unverified.**
Spot-check a sample of competitor codes against the document-tab "SUBMITTED BY"
attribution before any share number goes in the memo. If a competitor's LOGCODE
turns out to mean "collected the samples as a subcontractor," every number in
the memo measures something other than what it claims.

### Hard caveat

**EDF covers roughly 30% of actual cases.** Any share claim must be explicitly
scoped to EDF-covered sites. `regulatory_activities.txt` gives approximately
100% coverage of open LUST sites and is the better basis for dormancy analysis;
rebuild the regional inventory on it rather than on EDF.

### Unexplored lead

`SITE_HISTORY` in `sites.txt` is a free-text narrative that names consulting
firms with dates in plain English ("Campbell Geo Inc. implemented an additional
site assessment in April 2010"). Unstructured and would need extraction, but it
covers sites EDF does not. Possible answer for the 70% EDF misses. Not a
priority until the memo is otherwise done.

## Domain glossary

Orientation only. Anything load-bearing gets sourced from the Water Board, not
recalled.

- **LUST** — Leaking Underground Storage Tank. Mostly gas stations.
- **SLIC / Cleanup Program Site** — the non-UST cleanup track. Dry cleaners
  usually land here or in DTSC's EnviroStor. Sacramento has ~487 open Cleanup
  Program cases, second statewide, so this track is not a minor case type.
- **EDF** — Electronic Deliverable Format, the required format for lab data.
  **ESI** is the broader submittal program.
- **LOGCODE** — the company that collected the samples. **LABCODE** — the
  analytical laboratory, not the consultant.
- **RWQCB** — Regional Water Quality Control Board, nine regions. Many UST
  cases are instead overseen by a county agency under a Local Oversight Program.
- Petroleum: TPH-g, benzene and the other BTEX compounds, MTBE. Dry cleaner
  solvents: PCE and its breakdown products TCE, cis-1,2-DCE, vinyl chloride.

## Hard constraints

**No machine learning.** No conversion labels exist anywhere in this data, so
there is nothing to train on. Do not propose a classifier.

**No composite scores.** The owner ranks; the tool filters and sorts. Factual
columns only.

**Straight-line haversine distance** is an accepted proxy for drive time. Do not
add a routing API.

**Final analytical outputs are `.xlsx`.** The office opens Excel, not notebooks. The
site browser is the exception: it is a reference tool, not an analytical output.

**Open status alone is not a signal.** Dormant open sites with no recent
activity are the actionable leads. Recently active sites have an incumbent.

## How to work with me

I took one Python class and I am rusty. I need to defend this project in
interviews, which means I have to understand every load-bearing decision in it.

Write freely: file profiling, plots, Excel formatting, geospatial boilerplate,
debugging tracebacks, notebook-to-script refactors, README, argparse, shell
diagnostics.

Do not write finished code for: merge and join logic, filter and window logic
in the weekly report, interpretation of the competitor results. Explain the
approach and the tradeoff and let me type it. If I ask for the code anyway,
give it, then ask me something that checks whether I understand it.

Verification tasks are always fine to hand off. "Check whether this key is
unique" is different from "write the join."

Be blunt. Push back when the logic is weak or a tradeoff is being ignored.
Give me the conclusion first, then the reasoning. Do not let me spend an
afternoon on comfortable technical work while a dependency that routes through
the owner or the PM sits unsent.

## Open items

Ordered by whether they block someone else.

0. **Ship the county site browser by Monday Dec 14.** Everything below waits.
   Live as of 2026-12-09; see Status under Current goal for what remains.
   - **Email GeoTracker support** asking them to allowlist a nightly automated
     download of the statewide zip, or for an official feed. The only route
     off the laptop runner; depends on their response time.
   - **Owner checks the site on her phone.**

1. **Get Stratus's working county list from the owner.** Blocks the report ordering.
2. **Spot-check competitor LOGCODEs.** Blocks the entire Track B memo.
3. Write `src/weekly_report.py` and answer the four decisions above.
4. ~~Resolve the June/July entry-lag question.~~ Resolved 2026-12-09: backdated.
5. Rebuild regional site inventory on `regulatory_activities` recency to
   replace the EDF coverage caveat.
6. Portfolio writeup, August 31: the scope pivot, the two stale data sources
   caught before they were built on, the 1940 date-floor false positive found
   by validation, the order-of-magnitude difference between filtered and
   unfiltered case rates, methodology, and results with specific numbers.
