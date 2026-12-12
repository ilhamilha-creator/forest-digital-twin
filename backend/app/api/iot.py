"""IoT + biodiversity API — simulated sensors clearly flagged."""

from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import func

from flask_jwt_extended import jwt_required

from app.extensions import db
from app.models.iot import BiodiversityObservation, Sensor, SensorReading

bp = Blueprint("iot", __name__, url_prefix="/api/v1")


@bp.get("/iot/sensors")
@jwt_required()
def sensors():
    rows = Sensor.query.order_by(Sensor.code).all()
    return jsonify(
        [
            {
                "id": str(s.id),
                "code": s.code,
                "zone_id": str(s.zone_id),
                "type": s.sensor_type,
                "lat": s.lat,
                "lon": s.lon,
                "simulated": s.simulated,
                "status": s.status,
            }
            for s in rows
        ]
    )


@bp.get("/iot/readings/latest")
@jwt_required()
def latest_readings():
    """Most recent reading per sensor."""
    sub = (
        db.session.query(
            SensorReading.sensor_id, func.max(SensorReading.ts).label("mx")
        )
        .group_by(SensorReading.sensor_id)
        .subquery()
    )
    rows = (
        db.session.query(SensorReading, Sensor.code)
        .join(sub, (SensorReading.sensor_id == sub.c.sensor_id) & (SensorReading.ts == sub.c.mx))
        .join(Sensor, Sensor.id == SensorReading.sensor_id)
        .all()
    )
    return jsonify(
        [
            {
                "sensor_code": code,
                "ts": r.ts.isoformat() if r.ts else None,
                "metric": r.metric,
                "value": r.value,
                "unit": r.unit,
                "nature": r.nature,
            }
            for r, code in rows
        ]
    )


@bp.get("/iot/readings/timeseries")
@jwt_required()
def timeseries():
    code = request.args.get("sensor")
    hours = int(request.args.get("hours", 24))
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    q = (
        db.session.query(SensorReading, Sensor.code)
        .join(Sensor, Sensor.id == SensorReading.sensor_id)
        .filter(SensorReading.ts >= since)
        .order_by(SensorReading.ts)
    )
    if code:
        q = q.filter(Sensor.code == code)
    rows = q.limit(5000).all()
    return jsonify(
        [
            {
                "sensor_code": c,
                "ts": r.ts.isoformat() if r.ts else None,
                "metric": r.metric,
                "value": r.value,
                "unit": r.unit,
                "nature": r.nature,
            }
            for r, c in rows
        ]
    )


@bp.get("/biodiversity/summary")
@jwt_required()
def biodiversity_summary():
    total = db.session.query(func.count(BiodiversityObservation.id)).scalar() or 0
    species = (
        db.session.query(func.count(func.distinct(BiodiversityObservation.species)))
        .filter(BiodiversityObservation.species.isnot(None))
        .scalar()
        or 0
    )
    top = (
        db.session.query(
            BiodiversityObservation.species,
            BiodiversityObservation.scientific_name,
            func.count().label("n"),
        )
        .group_by(BiodiversityObservation.species, BiodiversityObservation.scientific_name)
        .order_by(func.count().desc())
        .limit(15)
        .all()
    )
    by_kingdom = (
        db.session.query(BiodiversityObservation.kingdom, func.count())
        .group_by(BiodiversityObservation.kingdom)
        .all()
    )
    return jsonify(
        {
            "total_observations": total,
            "distinct_species": species,
            "source": "GBIF",
            "top_species": [
                {"species": s, "scientific_name": n, "count": c} for s, n, c in top
            ],
            "by_kingdom": [{"kingdom": k, "count": c} for k, c in by_kingdom],
        }
    )


@bp.get("/biodiversity/occurrences")
@jwt_required()
def biodiversity_occurrences():
    limit = min(int(request.args.get("limit", 500)), 2000)
    offset = int(request.args.get("offset", 0))
    rows = (
        BiodiversityObservation.query.order_by(BiodiversityObservation.event_date.desc().nullslast())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return jsonify(
        [
            {
                "scientific_name": o.scientific_name,
                "common_name": o.common_name,
                "species": o.species,
                "kingdom": o.kingdom,
                "lat": o.lat,
                "lon": o.lon,
                "event_date": o.event_date.isoformat() if o.event_date else None,
                "basis_of_record": o.basis_of_record,
                "source": o.source,
            }
            for o in rows
        ]
    )
