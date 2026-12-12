"""Alert lifecycle — new → acknowledged → in_progress → resolved | false_positive.

Every alert stores the values and thresholds that triggered it, plus per-factor
contributions so the UI can explain *why* it fired.
"""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import UUID

from app.extensions import db


class AlertSeverity(str, enum.Enum):
    WARNING = "warning"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, enum.Enum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    FALSE_POSITIVE = "false_positive"


class AlertType(str, enum.Enum):
    DROUGHT_STRESS = "drought_stress"
    FIRE_RISK = "fire_risk"
    VEGETATION_ANOMALY = "vegetation_anomaly"
    SENSOR_ANOMALY = "sensor_anomaly"


class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type = db.Column(db.Enum(AlertType, name="alert_type"), nullable=False)
    severity = db.Column(db.Enum(AlertSeverity, name="alert_severity"), nullable=False)
    status = db.Column(
        db.Enum(AlertStatus, name="alert_status"),
        default=AlertStatus.NEW,
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    # Explainability payload: {values:{...}, thresholds:{...}, contributions:{...}}
    explanation = db.Column(db.JSON, nullable=False)
    dedup_key = db.Column(db.String(120), index=True)  # zone+type+date bucket
    triggered_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    resolved_at = db.Column(db.DateTime(timezone=True))
    resolved_by = db.Column(db.String(120))


class AlertAction(db.Model):
    """History of interventions on an alert."""

    __tablename__ = "alert_actions"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("alerts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action = db.Column(db.String(40), nullable=False)  # status change / note
    actor = db.Column(db.String(120), nullable=False)
    note = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
