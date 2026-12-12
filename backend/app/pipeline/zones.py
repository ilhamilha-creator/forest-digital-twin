"""Zone creation: clip a regular grid to the parcel polygon (PostGIS)."""

import uuid

from geoalchemy2.shape import from_shape
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

from app.extensions import db
from app.models.geo import Zone, ZoneStatus
from app.pipeline.parcel import GRID_N, PARCEL_BBOX, PARCEL_POLYGON


def _parcel_shape():
    return shape({"type": "Polygon", "coordinates": [PARCEL_POLYGON]})


def _grid_cells():
    minx, miny, maxx, maxy = PARCEL_BBOX
    parcel = _parcel_shape()
    cells = []
    dx = (maxx - minx) / GRID_N
    dy = (maxy - miny) / GRID_N
    for i in range(GRID_N):
        for j in range(GRID_N):
            cell = box(minx + i * dx, miny + j * dy, minx + (i + 1) * dx, miny + (j + 1) * dy)
            inter = cell.intersection(parcel)
            if not inter.is_empty and inter.area > 1e-6:
                for geom in getattr(inter, "geoms", [inter]):
                    if geom.geom_type == "Polygon" and geom.area > 1e-6:
                        cells.append(geom)
    return cells


def ensure_zones() -> list[Zone]:
    """Idempotent: create grid zones + one parcel-level zone if missing."""
    existing = Zone.query.count()
    if existing:
        return Zone.query.all()

    cells = _grid_cells()
    zones = []
    parcel = _parcel_shape()

    # Parcel-level aggregate zone
    agg = Zone(
        id=uuid.uuid4(),
        code="PARCELLE",
        name="Parcelle Nord-Rif A1 (ensemble)",
        geom=from_shape(parcel, srid=4326),
        centroid_lat=35.22,
        centroid_lon=-5.30,
        area_ha=parcel.area * 111.32 * 111.32 * 0.7,  # approx, documented
    )
    zones.append(agg)

    for idx, cell in enumerate(cells):
        c = cell.centroid
        z = Zone(
            id=uuid.uuid4(),
            code=f"M{idx + 1:02d}",
            name=f"Maille {idx + 1:02d}",
            geom=from_shape(cell, srid=4326),
            centroid_lat=c.y,
            centroid_lon=c.x,
            area_ha=cell.area * 111.32 * 111.32 * 0.7,
        )
        zones.append(z)

    for z in zones:
        db.session.add(z)
        db.session.add(ZoneStatus(zone_id=z.id))
    db.session.commit()
    print(f"created {len(zones)} zones ({len(cells)} meshes + parcel)")
    return zones


if __name__ == "__main__":
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app import create_app

    app = create_app()
    with app.app_context():
        db.create_all()
        ensure_zones()
