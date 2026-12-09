# %%
# Block 1: Constants. Every tunable decision lives here.
import argparse
import json
import os
import smtplib
import sys
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

WINDOW_DAYS = 7                    # provisional, pending the entry-lag question
BUCKETS = ["NEW_CASE", "REOPEN"]
CASE_TYPES = ["LUST Cleanup Site", "Cleanup Program Site"]
PRIORITY_COUNTIES = [
    "VENTURA",
    "SACRAMENTO", "PLACER", "EL DORADO", "YOLO",
    "SAN JOAQUIN", "SOLANO", "SUTTER", "AMADOR",
]

BUCKET_LABEL = {"NEW_CASE": "New case", "REOPEN": "Reopened"}

try:
    ROOT = Path(__file__).resolve().parents[1]
    _IN_SCRIPT = True
except NameError:
    ROOT = Path.cwd()
    if ROOT.name in ("notebooks", "src"):
        ROOT = ROOT.parent
    _IN_SCRIPT = False

if _IN_SCRIPT and "ipykernel" not in sys.modules:
    p = argparse.ArgumentParser(description="Build the weekly GeoTracker report.")
    p.add_argument("--snapshot", default=date.today().isoformat())
    p.add_argument("--send", action="store_true", help="Actually send. Default is dry run.")
    p.add_argument("--to", default=os.environ.get("REPORT_TO", ""))
    args = p.parse_args()
    SNAPSHOT, SEND, TO = args.snapshot, args.send, args.to
else:
    SNAPSHOT, SEND, TO = "2026-08-10", False, ""

PROC = ROOT / "data" / "processed" / SNAPSHOT
print(f"snapshot {SNAPSHOT}, send={SEND}")


# %%
# Block 2: Load, and refuse to run on a stale snapshot.
manifest = json.loads((PROC / "manifest.json").read_text())
events = pd.read_parquet(PROC / "events.parquet")
print(f"{len(events):,} events, max status date {manifest['max_status_date']}")

prior_dirs = sorted(
    d for d in (ROOT / "data" / "processed").iterdir()
    if d.is_dir() and d.name < SNAPSHOT and (d / "manifest.json").exists()
)
if prior_dirs:
    prior = json.loads((prior_dirs[-1] / "manifest.json").read_text())
    print(f"prior snapshot {prior['snapshot']}, max status date {prior['max_status_date']}")
    if manifest["max_status_date"] <= prior["max_status_date"]:
        raise SystemExit(
            f"ABORT: max status date has not advanced since {prior['snapshot']}. "
            "The download probably failed. Not sending."
        )
    if abs(manifest["sites_rows"] - prior["sites_rows"]) > prior["sites_rows"] * 0.02:
        raise SystemExit(
            f"ABORT: site count moved from {prior['sites_rows']:,} to "
            f"{manifest['sites_rows']:,}. Investigate before sending."
        )
else:
    print("no prior snapshot, skipping freshness check")



    # %%
# Block 3: Filter to the reporting window.
END = pd.Timestamp(SNAPSHOT)
START = END - pd.Timedelta(days=WINDOW_DAYS)

rows = events[
    events["BUCKET"].isin(BUCKETS)
    & events["CASE_TYPE"].isin(CASE_TYPES)
    & (events["EVENT_DATE"] > START)
    & (events["EVENT_DATE"] <= END)
].copy()

print(f"window {START.date()} to {END.date()}: {len(rows)} events")
print(rows["BUCKET"].value_counts().to_dict())


# %%
# Block 4: Sort. Priority counties first, in the order given.
rank = {c: i for i, c in enumerate(PRIORITY_COUNTIES)}
rows["_rank"] = rows["COUNTY_CLEAN"].map(rank).fillna(999).astype(int)
rows = rows.sort_values(
    ["_rank", "COUNTY_CLEAN", "EVENT_DATE"], ascending=[True, True, False]
)

# Display name: never render a blank row.
rows["DISPLAY_NAME"] = (
    rows["BUSINESS_NAME"].fillna("").str.strip().replace("", pd.NA)
    .fillna(rows["CITY"].fillna("").str.strip().replace("", pd.NA))
    .fillna(rows["GLOBAL_ID"])
)
rows["URL"] = (
    "https://geotracker.waterboards.ca.gov/profile_report?global_id="
    + rows["GLOBAL_ID"]
)


# %%
# Block 5: Render.
def render_html(df: pd.DataFrame) -> str:
    if df.empty:
        return "<p>No new or reopened cleanup cases this week.</p>"

    parts = [
        "<p>GeoTracker cleanup cases opened or reopened between "
        f"{START.date()} and {END.date()}.</p>",
        "<table cellpadding='6' cellspacing='0' border='1' "
        "style='border-collapse:collapse;font-family:sans-serif;font-size:13px'>",
        "<tr style='background:#eee'><th>Type</th><th>Site</th><th>City</th>"
        "<th>County</th><th>Case type</th><th>Date</th><th>Agency</th></tr>",
    ]
    for _, r in df.iterrows():
        highlight = " style='background:#fff8e1'" if r["_rank"] < 999 else ""
        parts.append(
            f"<tr{highlight}>"
            f"<td>{BUCKET_LABEL[r['BUCKET']]}</td>"
            f"<td><a href='{r['URL']}'>{r['DISPLAY_NAME']}</a></td>"
            f"<td>{r['CITY'] or ''}</td>"
            f"<td>{str(r['COUNTY_CLEAN']).title()}</td>"
            f"<td>{r['CASE_TYPE']}</td>"
            f"<td>{r['EVENT_DATE'].date()}</td>"
            f"<td>{r['LEAD_AGENCY'] or ''}</td>"
            "</tr>"
        )
    parts.append("</table>")
    parts.append(
        f"<p style='color:#666;font-size:11px'>Source: GeoTracker statewide "
        f"download, snapshot {SNAPSHOT}. LUST and Cleanup Program cases only. "
        f"Highlighted rows are priority counties.</p>"
    )
    return "\n".join(parts)


html = render_html(rows)
subject = f"GeoTracker: {len(rows)} new/reopened cases, week ending {END.date()}"
print(subject)


# %%
# Block 6: Send, or don't.
if rows.empty:
    print("Nothing to report. Not sending.")
elif not SEND:
    out = ROOT / "output" / f"weekly_report_{SNAPSHOT}.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html)
    print(f"DRY RUN. Wrote {out}")
else:
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASSWORD"]
    if not TO:
        raise SystemExit("No recipient. Pass --to or set REPORT_TO.")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = TO
    msg.set_content(f"{len(rows)} new or reopened cases. HTML view required.")
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, password)
        s.send_message(msg)
    print(f"Sent to {TO}")




