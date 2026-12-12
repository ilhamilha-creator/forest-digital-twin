"""IoT models — simulated sensors (Phase 6).

IMPORTANT: every row is marked simulated. No real hardware exists.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import UUID

from app.extensions import db


class Sensor(db.Model):
    __tablename__ = "sensors"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = db.Column(db.String(40), unique=True, nullable=False)
    zone_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensor_type = db.Column(db.String(40), nullable=False)  # temp|humidity|soil_moisture|smoke
    lat = db.Column(db.Float, nullable=False)
    lon = db.Column(db.Float, nullable=False)
    simulated = db.Column(db.Boolean, nullable=False, default=True)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class SensorReading(db.Model):
    __tablename__ = "sensor_readings"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sensor_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ts = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    metric = db.Column(db.String(40), nullable=False)
    value = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=True)
    nature = db.Column(db.String(20), nullable=False, default="simulated")
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class BiodiversityObservation(db.Model):
    """GBIF occurrence — real data, source='gbif'."""

    __tablename__ = "biodiversity_observations"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    taxon_key = db.Column(db.Integer, nullable=False, index=True)
    scientific_name = db.Column(db.String(200), nullable=False)
    common_name = db.Column(db.String(200), nullable=True)
    kingdom = db.Column(db.String(60), nullable=True)
    phylum = db.Column(db.String(60), nullable=True)
    class_name = db.Column(db.String(60), nullable=True)
    order_name = db.Column(db.String(60), nullable=True)
    family = db.Column(db.String(60), nullable=True)
    genus = db.Column(db.String(120), nullable=True)
    species = db.Column(db.String(120), nullable=True)
    lat = db.Column(db.Float, nullable=True)
    lon = db.Column(db.Float, nullable=True)
    event_date = db.Column(db.Date, nullable=True)
    basis_of_record = db.Column(db.String(60), nullable=True)
    source = db.Column(db.String(40), nullable=False, default="gbif")
    ingested_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
