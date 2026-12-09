# %%
from pathlib import Path
import pandas as pd

ROOT = Path.home() / "Projects" / "geotracker-leads"
SNAP_DATE = pd.Timestamp("2026-08-24")

CASE_TYPES = ["LUST Cleanup Site", "Cleanup Program Site"]

old = pd.read_parquet(ROOT / "data/processed/2026-08-10/events.parquet")
new = pd.read_parquet(ROOT / "data/processed/2026-08-24/events.parquet")
print(f"old: {len(old):,} events   new: {len(new):,} events")

# %%
arrived = new[~new["GLOBAL_ID"].isin(set(old["GLOBAL_ID"]))]
arrived = arrived[arrived["CASE_TYPE"].isin(CASE_TYPES)]
print(f"{len(arrived):,} new site-events in scope")

lag = (SNAP_DATE - pd.to_datetime(arrived["STATUS_DATE"], errors="coerce")).dt.days
lag = lag[lag.between(0, 3650)]   # drop the year-9999 garbage and future dates

print(lag.describe())
print(lag.quantile([0.5, 0.9, 0.95, 0.99]))
print(f"share beyond 30 days: {(lag > 30).mean():.1%}")

# %%
lag.clip(upper=120).hist(bins=40)
# %%
