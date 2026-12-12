"""ZoneMetric — spatio-temporal measurements with mandatory provenance.

Every row states where the value comes from and what it is:
  source   : 'sentinel-2-l2a' | 'open-meteo' | 'copernicus-dem' | ...
  observed_at : nominal acquisition/observation date
  ingested_at : when we fetched it
  nature   : 'observed' | 'interpolated' | 'predicted' | 'simulated'
  quality  : e.g. cloud_cover_pct for satellite rows
"""

import enum
import uuid

from sqlalchemy.dialects.postgresql import UUID

from app.extensions import db


class DataNature(str, enum.Enum):
    OBSERVED = "observed"
    INTERPOLATED = "interpolated"
    PREDICTED = "predicted"
    SIMULATED = "simulated"


class ZoneMetric(db.Model):
    __tablename__ = "zone_metrics"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_date = db.Column(db.Date, nullable=False, index=True)
    metric = db.Column(db.String(40), nullable=False)  # ndvi|ndmi|nbr|temp|...
    value = db.Column(db.Float, nullable=False)
    source = db.Column(db.String(60), nullable=False)
    nature = db.Column(db.Enum(DataNature, name="data_nature"), nullable=False)
    observed_at = db.Column(db.DateTime(timezone=True))
    ingested_at = db.Column(
        db.DateTime(timezone=True), default=db.func.now(), nullable=False
    )
    quality = db.Column(db.JSON)  # {cloud_cover_pct, s2_tile, ...}

    __table_args__ = (
        db.UniqueConstraint(
            "zone_id", "metric_date", "metric", "source", name="uq_metric"
        ),
    )
