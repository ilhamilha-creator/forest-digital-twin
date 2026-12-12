"""Geospatial & metrics API — zones, GeoJSON, time series, timeline.

Every metric payload carries provenance: source, observed_at, nature.
"""

from datetime import date

from flask import Blueprint, jsonify, request
from sqlalchemy import func, select

from app.extensions import db
from app.models.geo import Zone, ZoneStatus
from app.models.metrics import ZoneMetric
from app.pipeline.parcel import PARCEL_POLYGON
from app.security import require_roles

bp = Blueprint("data", __name__, url_prefix="/api/v1")

METRICS_WHITELIST = {"ndvi", "ndmi", "nbr", "temp_c", "humidity_pct", "wind_kmh", "precip_mm"}


def _zone_geojson_row(zone: Zone):
    wkb = db.session.execute(
        db.select(func.ST_AsGeoJSON(Zone.geom)).where(Zone.id == zone.id)
    ).scalar()
    import json

    geom = json.loads(wkb)
    status = db.session.get(ZoneStatus, zone.id)
    return {
        "type": "Feature",
        "geometry": geom,
        "properties": {
            "id": str(zone.id),
            "code": zone.code,
            "name": zone.name,
            "area_ha": zone.area_ha,
            "health_score": status.health_score if status else None,
            "risk_level": status.risk_level if status else None,
        },
    }


@bp.get("/zones")
def list_zones():
    zones = Zone.query.order_by(Zone.code).all()
    return jsonify(
        [
            {
                "id": str(z.id),
                "code": z.code,
                "name": z.name,
                "area_ha": z.area_ha,
                "centroid": [z.centroid_lon, z.centroid_lat],
            }
            for z in zones
        ]
    )


@bp.get("/zones/geojson")
def zones_geojson():
    zones = Zone.query.order_by(Zone.code).all()
    return jsonify(
        {
            "type": "FeatureCollection",
            "features": [_zone_geojson_row(z) for z in zones],
            "parcel": {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [PARCEL_POLYGON],
                },
                "properties": {"approximate": True},
            },
        }
    )


@bp.get("/zones/<zone_id>")
def zone_detail(zone_id):
    import uuid as _uuid

    try:
        zone_uuid = _uuid.UUID(zone_id)
    except ValueError:
        return jsonify({"error": "invalid_zone_id"}), 400
    zone = db.session.get(Zone, zone_uuid)
    if zone is None:
        return jsonify({"error": "zone_not_found"}), 404
    status = db.session.get(ZoneStatus, zone.id)
    return jsonify(
        {
            "id": str(zone.id),
            "code": zone.code,
            "name": zone.name,
            "area_ha": zone.area_ha,
            "centroid": [zone.centroid_lon, zone.centroid_lat],
            "status": {
                "health_score": status.health_score if status else None,
                "risk_level": status.risk_level if status else None,
                "risk_fire": status.risk_fire if status else None,
                "risk_drought": status.risk_drought if status else None,
            },
        }
    )


@bp.get("/metrics")
def metrics():
    """Time series for a zone (or all zones when zone_id omitted).

    Query params: metric (required), zone_id, from (YYYY-MM-DD), to, nature.
    """
    metric = request.args.get("metric", "")
    if metric not in METRICS_WHITELIST:
        return jsonify({"error": "invalid_metric", "allowed": sorted(METRICS_WHITELIST)}), 400

    q = db.select(ZoneMetric).where(ZoneMetric.metric == metric)
    zone_id = request.args.get("zone_id")
    if zone_id:
        import uuid as _uuid

        try:
            zone_id = _uuid.UUID(zone_id)
        except ValueError:
            return jsonify({"error": "invalid_zone_id"}), 400
        q = q.where(ZoneMetric.zone_id == zone_id)
    if request.args.get("from"):
        q = q.where(ZoneMetric.metric_date >= request.args["from"])
    if request.args.get("to"):
        q = q.where(ZoneMetric.metric_date <= request.args["to"])
    if request.args.get("nature"):
        from app.models.metrics import DataNature

        try:
            nature = DataNature(request.args["nature"])
        except ValueError:
            return jsonify({"error": "invalid_nature"}), 400
        q = q.where(ZoneMetric.nature == nature)

    rows = db.session.execute(q.order_by(ZoneMetric.metric_date)).scalars().all()
    return jsonify(
        [
            {
                "date": r.metric_date.isoformat(),
                "value": r.value,
                "zone_id": str(r.zone_id),
                "source": r.source,
                "nature": r.nature.value,
                "observed_at": r.observed_at.isoformat() if r.observed_at else None,
                "quality": r.quality,
            }
            for r in rows
        ]
    )


@bp.get("/metrics/latest")
def metrics_latest():
    """Latest value per (zone, metric) — powers map layers & KPIs."""
    sub = (
        db.select(
            ZoneMetric.zone_id,
            ZoneMetric.metric,
            func.max(ZoneMetric.metric_date).label("max_date"),
        )
        .group_by(ZoneMetric.zone_id, ZoneMetric.metric)
        .subquery()
    )
    rows = db.session.execute(
        db.select(ZoneMetric)
        .join(
            sub,
            (ZoneMetric.zone_id == sub.c.zone_id)
            & (ZoneMetric.metric == sub.c.metric)
            & (ZoneMetric.metric_date == sub.c.max_date),
        )
        .where(ZoneMetric.metric.in_(sorted(METRICS_WHITELIST)))
    ).scalars().all()
    return jsonify(
        [
            {
                "zone_id": str(r.zone_id),
                "metric": r.metric,
                "date": r.metric_date.isoformat(),
                "value": r.value,
                "source": r.source,
                "nature": r.nature.value,
            }
            for r in rows
        ]
    )


@bp.get("/timeline")
def timeline():
    """Distinct observation dates + forecast horizon marker for the timeline UI."""
    dates = (
        db.session.execute(
            db.select(func.distinct(ZoneMetric.metric_date))
            .where(ZoneMetric.metric == "ndvi")
            .order_by(ZoneMetric.metric_date)
        )
        .scalars()
        .all()
    )
    return jsonify(
        {
            "observed_dates": [d.isoformat() for d in dates],
            "forecast_horizon_days": 7,
            "note": "predicted segment populated by ML service (Phase 4)",
        }
    )
