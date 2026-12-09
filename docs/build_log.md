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
403 from GeoTracker's bot protection, so the link was checked by hand in a
browser.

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

## Pending

- **Orphan history rows in normalize.py.** Why a threshold, not "always drop"
  or "always raise." _Syon to write._
