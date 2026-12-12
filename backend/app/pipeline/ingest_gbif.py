"""GBIF biodiversity ingestion — real occurrence data for the parcel bbox.

Fetches occurrences from the GBIF API (no auth needed), stores them in
biodiversity_observations. Run: python -m app.pipeline.ingest_gbif [--limit N]
"""

import argparse

import requests
from sqlalchemy import func

from app import create_app
from app.extensions import db
from app.models.iot import BiodiversityObservation
from app.pipeline.parcel import PARCEL_BBOX  # (min_lon, min_lat, max_lon, max_lat)

GBIF_BASE = "https://api.gbif.org/v1/occurrence/search"


def fetch_occurrences(limit=3000):
    params = {
        "decimalLatitude": f"{PARCEL_BBOX[1]},{PARCEL_BBOX[3]}",
        "decimalLongitude": f"{PARCEL_BBOX[0]},{PARCEL_BBOX[2]}",
        "hasCoordinate": "true",
        "limit": min(limit, 300),
        "offset": 0,
    }
    results = []
    while len(results) < limit:
        r = requests.get(GBIF_BASE, params=params, timeout=60)
        r.raise_for_status()
        data = r.json()
        batch = data.get("results", [])
        if not batch:
            break
        results.extend(batch)
        params["offset"] += len(batch)
        if params["offset"] >= data.get("count", 0):
            break
    return results[:limit]


def to_row(o):
    return BiodiversityObservation(
        taxon_key=o.get("taxonKey") or 0,
        scientific_name=o.get("scientificName") or "unknown",
        common_name=o.get("vernacularName"),
        kingdom=o.get("kingdom"),
        phylum=o.get("phylum"),
        class_name=o.get("class"),
        order_name=o.get("order"),
        family=o.get("family"),
        genus=o.get("genus"),
        species=o.get("species"),
        lat=o.get("decimalLatitude"),
        lon=o.get("decimalLongitude"),
        event_date=_parse_date(o.get("eventDate")),
        basis_of_record=o.get("basisOfRecord"),
    )


def _parse_date(s):
    if not s:
        return None
    try:
        return __import__("datetime").date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=2000)
    args = ap.parse_args()

    app = create_app()
    with app.app_context():
        existing = db.session.execute(
            func.count(BiodiversityObservation.id)
        ).scalar()
        if existing:
            print(f"already ingested: {existing} rows — skipping (delete table to refresh)")
            return

        occ = fetch_occurrences(args.limit)
        print(f"fetched {len(occ)} GBIF occurrences")
        for i, o in enumerate(occ):
            db.session.add(to_row(o))
            if i % 500 == 499:
                db.session.commit()
                print(f"  {i+1}/{len(occ)}")
        db.session.commit()
        print(f"stored {len(occ)} observations")


if __name__ == "__main__":
    main()
