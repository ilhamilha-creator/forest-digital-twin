"""Open-Meteo historical weather ingestion — real reanalysis/archive data.

Free API, no key. Daily aggregates at parcel centroid, stored per zone
(documented limitation: weather is spatially uniform across the parcel).

Run: python -m app.pipeline.ingest_weather [--start 2020-01-01] [--end 2026-12-01]
"""

import argparse
import os
import sys
import time
from datetime import date, datetime, timezone

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

import requests

from app import create_app
from app.extensions import db
from app.models.geo import Zone
from app.models.metrics import DataNature, ZoneMetric
from app.pipeline.parcel import PARCEL_CENTER

API = "https://archive-api.open-meteo.com/v1/archive"
DAILY_VARS = {
    "temperature_2m_mean": "temp_c",
    "relative_humidity_2m_mean": "humidity_pct",
    "wind_speed_10m_mean": "wind_kmh",
    "precipitation_sum": "precip_mm",
}


def fetch_daily(start: str, end: str) -> dict:
    params = {
        "latitude": PARCEL_CENTER[1],
        "longitude": PARCEL_CENTER[0],
        "start_date": start,
        "end_date": end,
        "daily": ",".join(DAILY_VARS.keys()),
        "timezone": "UTC",
    }
    res = requests.get(API, params=params, timeout=60)
    res.raise_for_status()
    return res.json()


def ingest(start: str, end: str, dry_run=False) -> int:
    data = fetch_daily(start, end)
    daily = data["daily"]
    # Weather is spatially uniform across the parcel (reanalysis at centroid).
    # Store once on the PARCELLE aggregate zone; per-zone consumers inherit it.
    zones = Zone.query.filter_by(code="PARCELLE").all()
    if not zones:
        print("no PARCELLE zone — run zones.ensure_zones() first")
        return 0

    written = 0
    dates = daily["time"]
    for i, d in enumerate(dates):
        try:
            metric_date = date.fromisoformat(d)
        except ValueError:
            continue
        for api_var, metric in DAILY_VARS.items():
            value = daily[api_var][i]
            if value is None:
                continue
            quality = {
                "openmeteo_elevation": data.get("elevation"),
                "note": "uniform value across parcel — station-level reanalysis",
            }
            for zone in zones:
                row = ZoneMetric(
                    zone_id=zone.id,
                    metric_date=metric_date,
                    metric=metric,
                    value=float(value),
                    source="open-meteo-archive",
                    nature=DataNature.OBSERVED,
                    observed_at=datetime.combine(
                        metric_date, datetime.min.time(), tzinfo=timezone.utc
                    ),
                    quality=quality,
                )
                if not dry_run:
                    db.session.merge(row)
                written += 1
        if i % 365 == 0:
            print(f"  {d} processed")
            time.sleep(0.2)

    if not dry_run:
        db.session.commit()
    print(f"{written} weather metric rows {'(dry run)' if dry_run else 'written'}")
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2026-12-01")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    app = create_app()
    with app.app_context():
        db.create_all()
        ingest(args.start, args.end, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
