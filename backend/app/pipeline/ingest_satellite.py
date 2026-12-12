"""Sentinel-2 L2A ingestion via Microsoft Planetary Computer STAC.

Real data, no credentials required (PC public STAC + SAS signing).
Per-zone NDVI / NDMI / NBR with SCL cloud masking.
Every stored metric: nature='observed', source='sentinel-2-l2a',
quality = {scene_id, cloud covers, zone_cloud_frac, baseline}.

Fast path: one windowed read per band over the parcel bbox (20 m grid),
then zonal means per analysis mesh — ~5 reads per scene instead of ~150.

Run inside backend container:
    python -m app.pipeline.ingest_satellite [--start 2025-01-01] [--end 2026-12-01] [--max-scenes 60]
"""

import argparse
import os
import sys
from datetime import datetime, timezone

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

import numpy as np
import planetary_computer
import rasterio
import shapely.wkb
from pyproj import Transformer
from pystac_client import Client
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
from shapely.geometry import shape, mapping
from shapely.ops import transform as shp_transform

from app import create_app
from app.extensions import db
from app.models.geo import Zone
from app.models.metrics import DataNature, ZoneMetric
from app.pipeline.parcel import PARCEL_BBOX
from app.pipeline.zones import ensure_zones

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-2-l2a"
BAND_KEYS = ("B04", "B08", "B11", "B12", "SCL")
TARGET_RES = 20.0  # metres — SCL native resolution
# SCL excluded: 0=no data,1=saturated,2=cast shadow,3=cloud shadow,8/9=cloud,10=cirrus,11=snow
CLOUDY_SCL = {0, 1, 2, 3, 8, 9, 10, 11}


def _search_items(start: str, end: str, max_scenes: int):
    client = Client.open(STAC_URL)
    search = client.search(
        collections=[COLLECTION],
        bbox=PARCEL_BBOX,
        datetime=f"{start}/{end}",
        query={"eo:cloud_cover": {"lt": 40}},
        max_items=max_scenes,
    )
    # least cloudy first — maximizes usable scenes within max_scenes
    return sorted(search.items(), key=lambda it: it.properties.get("eo:cloud_cover", 100))


def ingest_scene(item, zones_native, dry_run=False) -> int:
    item = planetary_computer.sign(item)
    hrefs = {
        k: item.assets[k].href if hasattr(item.assets[k], "href") else item.assets[k]["href"]
        for k in BAND_KEYS
        if k in item.assets
    }
    if not all(k in hrefs for k in BAND_KEYS):
        print(f"  skip {item.id}: missing bands")
        return 0

    dt = item.datetime.date()
    scene_id = item.id
    cloud = item.properties.get("eo:cloud_cover")

    # Reference grid from SCL (20 m native)
    with rasterio.open(hrefs["SCL"]) as scl_ds:
        scene_crs = scl_ds.crs
        minx, miny, maxx, maxy = rasterio.warp.transform_bounds(
            "EPSG:4326", scene_crs, *PARCEL_BBOX
        )
        window = from_bounds(minx - 100, miny - 100, maxx + 100, maxy + 100, scl_ds.transform)
        window = window.round_offsets().round_lengths()
        scl = scl_ds.read(1, window=window).astype("float32")
        grid_transform = rasterio.windows.transform(window, scl_ds.transform)

    h, w = scl.shape
    out_shape = (h, w)

    bands = {}
    for key in ("B04", "B08", "B11", "B12"):
        with rasterio.open(hrefs[key]) as ds:
            native_res = abs(ds.res[0])
            factor = native_res / TARGET_RES  # 10m→0.5? no: read window at target res
            # compute window in this dataset's pixels for same geographic extent
            win = from_bounds(minx - 100, miny - 100, maxx + 100, maxy + 100, ds.transform)
            win = win.round_offsets().round_lengths()
            # out_shape such that pixel size ≈ TARGET_RES in native units
            scale = ds.res[0] / TARGET_RES
            oh = max(1, int(round(win.height * scale)))
            ow = max(1, int(round(win.width * scale)))
            arr = ds.read(
                1, window=win, out_shape=(oh, ow),
                resampling=rasterio.enums.Resampling.bilinear, masked=False,
            ).astype("float32")
            # resample arr onto scl grid (h,w) if shapes differ
            if arr.shape != (h, w):
                from rasterio.warp import Resampling, reproject

                dst = np.zeros((h, w), dtype="float32")
                src_transform = rasterio.windows.transform(win, ds.transform)
                # adjust src_transform for out_shape scaling
                src_transform = rasterio.Affine(
                    src_transform.a * (win.width / ow),
                    src_transform.b,
                    src_transform.c,
                    src_transform.d,
                    src_transform.e * (win.height / oh),
                    src_transform.f,
                )
                reproject(
                    source=arr, destination=dst,
                    src_transform=src_transform, src_crs=scene_crs,
                    dst_transform=grid_transform, dst_crs=scene_crs,
                    resampling=Resampling.bilinear,
                )
                arr = dst
            bands[key] = arr

    # Zone masks on the 20 m grid
    zone_masks = {}
    for zone, geom_native in zones_native:
        try:
            zone_masks[zone.id] = geometry_mask(
                [mapping(geom_native)], out_shape=(h, w),
                transform=grid_transform, invert=True,
            )
        except Exception:
            continue

    valid_global = ~np.isin(scl, list(CLOUDY_SCL))
    scale = 1e-4
    red, nir = bands["B04"] * scale, bands["B08"] * scale
    swir1, swir2 = bands["B11"] * scale, bands["B12"] * scale
    ndvi_grid = (nir - red) / (nir + red + 1e-6)
    ndmi_grid = (nir - swir1) / (nir + swir1 + 1e-6)
    nbr_grid = (nir - swir2) / (nir + swir2 + 1e-6)

    written = 0
    zone_by_id = {z.id: z for z, _ in zones_native}
    for zone_id, zmask in zone_masks.items():
        valid = zmask & valid_global & np.isfinite(ndvi_grid)
        if valid.sum() < 10:
            continue
        zone = zone_by_id[zone_id]
        vals = {
            "ndvi": float(np.nanmean(ndvi_grid[valid])),
            "ndmi": float(np.nanmean(ndmi_grid[valid])),
            "nbr": float(np.nanmean(nbr_grid[valid])),
        }
        cloud_frac = float(1.0 - valid.sum() / max(zmask.sum(), 1))

        if dry_run:
            print(
                f"  {zone.code} {dt}: NDVI={vals['ndvi']:.3f} "
                f"NDMI={vals['ndmi']:.3f} NBR={vals['nbr']:.3f} "
                f"cloud={cloud_frac:.0%}"
            )
            continue

        quality = {
            "scene_id": scene_id,
            "scene_cloud_cover_pct": cloud,
            "zone_cloud_frac": round(cloud_frac, 3),
            "processing_baseline": item.properties.get("s2:processing_baseline"),
            "grid_res_m": TARGET_RES,
        }
        for metric, value in vals.items():
            row = ZoneMetric(
                zone_id=zone_id,
                metric_date=dt,
                metric=metric,
                value=value,
                source="sentinel-2-l2a",
                nature=DataNature.OBSERVED,
                observed_at=datetime.combine(dt, datetime.min.time(), tzinfo=timezone.utc),
                quality=quality,
            )
            db.session.merge(row)
            written += 1

    if not dry_run:
        db.session.commit()
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-06-01")
    ap.add_argument("--end", default="2026-12-01")
    ap.add_argument("--max-scenes", type=int, default=60)
    ap.add_argument("--monthly", action="store_true",
                    help="keep only the least-cloudy scene per (year, month)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    app = create_app()
    with app.app_context():
        db.create_all()
        ensure_zones()
        from sqlalchemy import func, select

        rows = db.session.execute(
            select(Zone, func.ST_AsBinary(Zone.geom)).order_by(Zone.code)
        ).all()
        base_geoms = [
            (z, shape(shapely.wkb.loads(bytes(wkb)))) for z, wkb in rows
        ]

        items = _search_items(args.start, args.end, args.max_scenes * (12 if args.monthly else 1))
        if args.monthly:
            best = {}
            for it in items:
                key = (it.datetime.year, it.datetime.month)
                if key not in best or it.properties.get("eo:cloud_cover", 100) < best[key].properties.get("eo:cloud_cover", 100):
                    best[key] = it
            items = sorted(best.values(), key=lambda it: it.datetime)
        print(f"{len(items)} scenes selected ({args.start} → {args.end}{', monthly' if args.monthly else ''})")
        total = 0
        for i, item in enumerate(items):
            cloud = item.properties.get("eo:cloud_cover")
            print(f"[{i + 1}/{len(items)}] {item.id} {item.datetime.date()} cloud={cloud}%")
            try:
                with rasterio.open(
                    planetary_computer.sign(item).assets["SCL"].href
                    if hasattr(planetary_computer.sign(item).assets["SCL"], "href")
                    else planetary_computer.sign(item).assets["SCL"]["href"]
                ) as ds:
                    crs = ds.crs
                transformer = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
                zones_native = [
                    (z, shp_transform(transformer.transform, g)) for z, g in base_geoms
                ]
                total += ingest_scene(item, zones_native, dry_run=args.dry_run)
            except Exception as e:
                print(f"  ERROR scene {item.id}: {e}")
        print(f"done — {total} metric rows {'(dry run)' if args.dry_run else 'written'}")


if __name__ == "__main__":
    main()
