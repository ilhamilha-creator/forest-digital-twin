"""Zone — analysis mesh (mailles) covering Parcelle Nord-Rif A1.

Zones are derived from a regular grid clipped to the parcel polygon
(PostGIS). Each zone carries a health/risk status per date.
"""

import uuid

from geoalchemy2 import Geometry
from sqlalchemy.dialects.postgresql import UUID

from app.extensions import db


class Zone(db.Model):
    __tablename__ = "zones"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    geom = db.Column(
        Geometry("POLYGON", srid=4326, spatial_index=True), nullable=False
    )
    centroid_lat = db.Column(db.Float)
    centroid_lon = db.Column(db.Float)
    area_ha = db.Column(db.Float)
    created_at = db.Column(
        db.DateTime(timezone=True), server_default=db.func.now()
    )


class ZoneStatus(db.Model):
    """Current denormalized status per zone — refreshed by scoring engine."""

    __tablename__ = "zone_statuses"

    zone_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("zones.id", ondelete="CASCADE"),
        primary_key=True,
    )
    health_score = db.Column(db.Float)  # 0-100
    risk_level = db.Column(db.String(20))  # low|moderate|high|critical
    risk_fire = db.Column(db.Float)
    risk_drought = db.Column(db.Float)
    last_alert_at = db.Column(db.DateTime(timezone=True))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=db.func.now(),
        onupdate=db.func.now(),
    )
