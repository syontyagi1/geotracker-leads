# Build log: county site browser

One entry per decision: what was decided, the numbers behind it, why, and
what was rejected. Newest at the bottom.

---

## 2026-12-09: Snapshot check before building

**What.** Pulled today's GeoTracker zip into `data/raw/snapshots/2026-12-09`
and ran `src/normalize.py` before writing any site code.

**Found.**
- Schema is unchanged since 2026-08-10: same 47 site columns and 3 history
  columns, the same 74 statuses, and none unmapped.
- Sites grew from 89,297 to 89,813: 544 IDs added, 28 removed.
- **Normalize fails.** One status-history row (`T10000025566`, a case closed
  in 1997) has no matching site. The August check that every history ID
  resolves no longer holds. The design rule "raise when the input isn't what
  we assumed" caught it, which is the rule working. But an unattended nightly
  job can't fail over one irrelevant 1997 row, so the rule needs a threshold.
- **Entry lag confirmed.** New cases (LUST + Cleanup only) went from 7 to 13
  for June 2026 and from 8 to 10 for July between the August and December
  snapshots. Entries are backdated, often by a month or more. This settles
  the June/July question left open in August.
- **20 active cases have no county.** All of them opened after Sep 2025.
  Those are the new cases the badge is meant to surface, and a county picker
  would hide them. All 20 can be recovered by looking up their city in the
  other sites in the same file.

**Why it matters.** Running against fresh data before building surfaced three
problems that would otherwise have reached the owner: a nightly job that
fails, missing new cases, and a badge that almost never fires.

---

## 2026-12-09: Profile link

`https://geotracker.waterboards.ca.gov/profile_report?global_id={GLOBAL_ID}`,
the same pattern as `weekly_reportV2.py`. It is built in the browser from the
ID rather than stored in the JSON, which keeps the file smaller. Scripts get a
403 from GeoTracker's bot protection (Cloudflare, see below), so the link has
to be checked by hand in a phone browser. **Not yet checked as of
2026-12-09.**

---

## 2026-12-09: sites.json design

One file of active cases, filtered by county in the browser. Measured on real
data: 6,450 records, 1.47 MB raw, about 281 KB gzipped. Per-county files were
rejected because they add 58 files for no gain at this size. Lat/lon are left
out until there is a map.

---

## 2026-12-09: Active case = current status starts with "OPEN" (Syon)

**Decision.** A site is active if its case type is LUST Cleanup Site or
Cleanup Program Site and its current normalized status starts with `OPEN`.
That gives 6,450 sites on 2026-12-09.

**Rejected.**
- Use the status buckets instead (6,557). The extra 107 are all "Transferred
  to Other Agency," which means someone else now owns the case, not that it is
  open here.
- Also drop Inactive (987) or Eligible for Closure (271). CLAUDE.md says
  dormant open sites are the actionable ones, so dropping Inactive would remove
  the best leads. The card shows the status, so the owner can judge.

**Why, in my words.** _Syon to write._

---

## 2026-12-09: Badge window = 90 days, date shown on badge (Syon)

**Decision.** A site gets a badge if it had a New case or Reopened event
within 90 days of the snapshot date. The badge shows the event date.

**Numbers (2026-12-09).** 30 days gives 1 badge statewide, 60 days gives 12,
and 90 days gives 31. The original 30-day spec assumed entries are keyed in
promptly, but they are backdated by a month or more (see the entry-lag entry
above), so a 30-day badge would almost never appear.

**Rejected.** Diff against last night's file to find "first seen" sites. It
is exact for backdated entries but needs state between runs, and one failed
night shifts every badge. Kept for v2.

**Why, in my words.** _Syon to write._

---

## 2026-12-09: normalize.py made safe to run unattended (Syon)

**Orphan threshold.** Events whose `GLOBAL_ID` has no site are dropped if
there are 10 or fewer (`MAX_ORPHANS`), with the count written to the manifest
as `events_dropped_orphan`. Above 10, the run raises. On 2026-12-09 there was 1
orphan; on 2026-08-10 there were 0.

**Date bound by snapshot, not clock.** The upper date bound was `today + 7`.
Reprocessing the August snapshot in December let a 2026-10-15 date through,
because "today" had moved. Bounding by the snapshot date restored August's 8
bad dates and its `max_status_date` of 2026-08-08. A rerun of any snapshot now
gives the same answer whenever it runs.

**Why a threshold, in my words.** _Syon to write._

---

## 2026-12-09: Badge window boundary bug (caught in testing)

The first version of `export_web.py` used `EVENT_DATE > window_start`, which
excludes an event exactly 90 days old. It dropped T10000025318, opened
2026-09-10, and gave 29 badges instead of the 31 counted in planning. Changed
to `>=`. The planning count was the check that caught it: two independent
counts of the same thing should agree.

---

## 2026-12-09: How the nightly job knows the data is stale

CLAUDE.md planned to commit `manifest.json` files so the next run could check
that `max_status_date` advanced. Dropped, for two reasons. `max_status_date`
legitimately doesn't advance over a weekend, so a nightly check would false-
alarm. And committing data files from Actions adds write access and noise.

**Instead, two checks in the workflow:**
- The zip's `Last-Modified` header must be under 48 hours old. One missed
  GeoTracker rebuild is tolerated; two in a row fail the run.
- The new `max_status_date` must not be earlier than the live site's. The live
  `sites.json` is the "previous run," with nothing committed.

A failed run never deploys, so the site keeps yesterday's data and shows its
"Data as of" date. GitHub emails the repo owner.

---

## 2026-12-09: Cloudflare blocks GitHub's cloud runners

**What happened.** The first nightly run failed at the download: HTTP 403,
four times in a row. The same URL downloaded fine from a home connection.

**How it was diagnosed.** Rather than guess, the download step was changed to
make one plain request on failure and log the response. The runner's log
showed `server: cloudflare`, `cf-mitigated: challenge` and a page titled
"Just a moment...". That is Cloudflare's bot challenge. GeoTracker's host is
now fronted by Cloudflare, which challenges data-center addresses and lets
home connections through. CLAUDE.md's "no bot blocking" was true from a laptop
in August but was never true for the cloud.

**Rejected.**
- Sending browser-like headers to get past the challenge. That is evading the
  site's bot protection, and it breaks without warning when the rules change.
- A rented cloud server. It's also a data-center address, so it most likely
  gets the same challenge.
- Per-county downloads or the 2021/2023 fallback sources. They're on the same
  host, or stale.

**Decision.** Split the workflow. A `fetch` job runs on a self-hosted runner on
Syon's Mac and does only the download with curl, then passes the zip to
`build` and `deploy` on GitHub's runners. If the Mac is asleep at 14:00 UTC,
GitHub queues the job for up to 24 hours and runs it when the Mac wakes.

**Costs, stated plainly.**
- Freshness now depends on a laptop. That breaks the CLAUDE.md principle that
  "a laptop asleep at 6am is not a system." It's a stopgap.
- The repo is public and jobs run on a personal machine. Mitigated by allowing
  only schedule and manual triggers (never `pull_request`) and requiring
  approval for outside contributors' workflows.

**Way off the laptop.** Ask the Water Board to allowlist the nightly download,
or move the runner to any always-on device on a home network. The workflow
doesn't change either way.

---

## 2026-12-09: First green run, and the bug only a clean machine finds

The second run got past the download and failed at unzip:
`cannot create extraction directory`. `unzip -d` creates only the last folder
in a path, and on a fresh runner `data/` doesn't exist because it's gitignored.
It never failed locally because `data/raw/snapshots/` had existed since August.

Fixed with `mkdir -p`. Then the whole build job was rerun locally from a clean
copy of the repo (`git archive`) plus only the zip, which reproduces the
runner's starting state. Lesson: "works on my machine" tests the machine,
not the code.

The third run was green end to end. Live at
https://syontyagi1.github.io/geotracker-leads/ with snapshot 2026-12-09: 6,450
sites, 58 counties, 31 badges, Sacramento 509.

---

## 2026-12-13: Design pass with Impeccable, two new files approved (Syon)

**Decision.** Run a design pass on the three `web/` files using the Impeccable
plugin for Claude Code (4.13.8, by Paul Bakaus). Syon approved two new files at
the project root for it: `PRODUCT.md` (who the page is for and the design
standard) and `DESIGN.md` (the finished design, written last). Nothing else is
created without asking.

**Limits.** Styling stays in `web/style.css`. `src/`, the workflow and the
`sites.json` contract are not touched. What data is shown, the active-case
definition and the 90-day badge window are not design decisions; a finding that
seems to need one changed gets flagged, not applied.

---

## 2026-12-13: Design pass, what changed and why

**How it was judged.** Two independent reviews of the page on real data: a
design critique (25/40) and a measured technical audit (14/20). Findings were
ranked by how much each one slows the owner down on a phone. Syon picked seven
to fix. Each fix was made, checked at phone and desktop width, and committed on
its own.

**Changed.**
- **Results open at the top of the list.** Searching or changing county kept the
  old scroll position, which could hide the best match and the new cases.
- **Search matches each word separately** across name, address and city. "arco
  elk grove" found nothing before, because the whole phrase was tested against
  one field at a time.
- **The whole card is the link**, not only a small line of text covering about
  10% of it. Cards are also shorter: 3-4 fit on a phone screen, up from 2-3.
- **Only the county picker and search stay pinned.** The bar went from 180px to
  88px, from 21% of a phone screen to 10%.
- **A search that finds nothing explains itself** and offers "Clear search". "0
  active cases" could be read as "that site doesn't exist".
- **Text sizes follow the user's font size setting.** They were fixed in px.
- **Polish:** visible field borders, dates that don't split across lines, even
  rows on wide screens, better screen reader labels.

**A tradeoff caught in testing.** Matching only the start of words would have
hidden 5 ExxonMobil sites from a search for "mobil". Mid-word matches are kept
but listed last. Hiding a real site is worse than showing an extra one.

**Not changed.** What data is shown, the active-case definition and the 90-day
badge window. The page still shows 6,450 cases and 31 badges on the 2026-12-09
data.

**Left for later.**
- Aerojet is 346 of Sacramento's 509 cases. Grouping them would shorten the list
  but could merge sites that aren't one facility. Ask the owner.
- Searching all counties at once.
- Smaller items: possible typing lag in the largest counties, marking opened
  profiles, long county names cut off in the picker.

**Checked on a real iPhone (Syon, 2026-12-13).** The live site passed: profile
link, searching from deep in a long list, and the Text Size setting.

---

## 2026-12-13: A second website, for new sites only (Syon)

**Decision.** Build a separate dashboard at `/geotracker-leads/dashboard/`. It
opens on newly added cleanup cases. Older cases are reached by search. The county
browser stays online unchanged, to show the design process.

**Why.** New cases are what the owner can act on. The county browser makes the
user pick from 58 counties to find about 30 new cases among 6,450.

**What counts as new.** A case is new on the first day it is an active cleanup
case, unless it was already open under another program. The county browser's rule
(opened in the last 90 days) misses cases that GeoTracker adds late.

Comparing the 2026-08-10 and 2026-12-09 snapshots, 145 cases joined the active list:

| what happened | cases | new? |
|---|---|---|
| new to GeoTracker | 76 | yes |
| already listed, mostly "Pending Review", then opened | 24 | yes |
| already open under another program, then relabeled (44 were Land Disposal) | 45 | no |

"First time the ID appears" was the first version of this rule. It was rejected
because it misses the 24.

On 2026-12-09 this gives 69 cases in the last 90 days. The old rule gives 31. Of
the 69, 33 had opened more than 90 days before they were added.

**How it works.** GeoTracker has no "date entered" column, so each run compares
today's open cases with the list the previous run saved (`seen.json`).

**Starting list.** `src/first_seen_seed.csv` holds the 11,653 cases open on
2026-12-09, in any program. The 100 new ones carry an added date:
- **70 from ID order.** IDs are handed out in sequence, so the latest opening date
  among all IDs up to a case's own is close to the day it was entered. Checked
  against three snapshots, the estimate was 2, 2 and 3 days early.
- **20 from the status date**, where it falls between the two snapshots. This can be
  late if the status changed again after the case opened.
- **10 unknown**, shown as "between Aug 10 and Dec 9".

**Windows.** 30 days on the home page, 90 behind "show more".

**The script stops instead of guessing** when the saved list is missing, damaged or
newer than the data, when open cases drop by more than 5%, or when one run finds
more than 40 new cases (likely a bulk relabeling).

**Known gap.** A case that opens under another program and is later relabeled as a
cleanup case is never shown as new.

**New files approved (Syon).** `src/export_dashboard.py`,
`src/first_seen_seed.csv`, `web/dashboard/index.html`, `web/dashboard/app.js`,
`web/dashboard/style.css`. Edits to `.gitignore` and `nightly.yml`.

**Why, in my words (Syon):**

## 2026-12-13: Dashboard design, direction B (Syon)

Mockups came from Claude Design. An audit against the real data found problems, and
Syon approved building direction B (list and details side by side) with the fixes.

**Changed from the mockups, and why:**
- **No large site count.** It pushed the first site down to 464px on a phone. It
  now starts at 337px.
- **Counties take at most two rows** until "Show all". With all 23, the first site
  started at 795px on an 800px-tall screen.
- **Two panes start at 1024px, not 900px.** At 900px the details didn't fit.
- **"About" on each estimated date**, not one line saying all dates are
  approximate. Dates will be exact once the nightly job runs.
- **Blank fields say "in the state's download".** The mockup said "Not on
  GeoTracker yet", but the case is on GeoTracker.
- **The opened date is bold when the gap is over 90 days**, not when the year
  differs. The year rule missed 11 sites, and in January it would flag new ones.
  Sites with only a date range count from the start of the range.
- **The county browser's stylesheet isn't linked.** Both pages use names like
  `.site` and `#list`, so its layout would leak in. The colors and sizes are copied.

**Why, in my words (Syon):**

## 2026-12-13: The dashboard joins the nightly job

**Where the previous list comes from.** Each run downloads `seen.json` from the live
dashboard, because generated data is never committed. The first run finds nothing
there and starts from the seed file. That is allowed only until 2026-12-23. After
that a missing list stops the run, because starting over would lose every date
recorded since.

**A dashboard failure doesn't stop the county browser.** Both sites deploy together,
so the last published dashboard files go out again, the county browser updates, and
the run is marked failed at the end. If the last files can't be fetched, nothing
deploys.

**Backup.** Each good run keeps a copy of `seen.json` for 90 days as the
`dashboard-seen` artifact.

**"About" for short gaps.** A date counts as exact only if the last run was within two
days. From three to seven days it says "about", and past seven it is a range.

**Tested** in a local copy with eight cases: first run, same-day rerun, next day,
four-day gap, too many new cases, one file missing, both missing after Dec 23, and
site unreachable.

**First run on GitHub (manual, 2026-12-13 evening): passed.** It found one new case,
Village Green Mixed-Use Project in San Lorenzo. The dashboard shows 10 sites in 30
days and 64 in 90, and the county browser still lists 6,450. Syon checked the
dashboard on an iPhone. The first scheduled run hasn't happened yet.

**Known issue.** The snapshot date is in UTC, so this run says Dec 14.

**Why, in my words (Syon):**
