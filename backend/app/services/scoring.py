"""Scoring engine — deterministic rules over real metrics.

Produces per-zone health_score, risk levels and alerts.
Thresholds are configurable (admin-editable later via /api/v1/admin/thresholds).
Every alert carries values + thresholds + factor contributions.
"""

import os
import statistics
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select

from app.extensions import db
from app.models.alerts import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.geo import Zone, ZoneStatus
from app.models.metrics import ZoneMetric

# --- Configurable thresholds (defaults; stored in DB later) ---
THRESHOLDS = {
    "ndvi_stress": 0.35,        # NDVI below → vegetation stress
    "ndmi_stress": 0.05,        # canopy water content low → drought
    "dry_days_fire": 10,        # consecutive days without rain → fire risk
    "temp_fire": 32.0,          # °C
    "humidity_fire": 30.0,      # %
    "wind_fire": 25.0,          # km/h
    "fwi_high": 30.0,
    "fwi_critical": 50.0,
}

# Seuils d'alerte configurables par variables d'environnement — les valeurs
# sont reprises dans le payload de chaque alerte créée (traçabilité).
ALERT_FIRE_THRESHOLD = float(os.environ.get("ALERT_FIRE_THRESHOLD", "50"))
ALERT_DROUGHT_THRESHOLD = float(os.environ.get("ALERT_DROUGHT_THRESHOLD", "50"))
ALERT_CRITICAL_THRESHOLD = float(os.environ.get("ALERT_CRITICAL_THRESHOLD", "70"))

RISK_LEVELS = ["low", "moderate", "high", "critical"]


def _latest_metric(zone_id, metric: str, before: date | None = None):
    q = (
        db.select(ZoneMetric)
        .where(ZoneMetric.zone_id == zone_id, ZoneMetric.metric == metric)
        .order_by(ZoneMetric.metric_date.desc())
        .limit(1)
    )
    if before:
        q = q.where(ZoneMetric.metric_date <= before)
    return db.session.execute(q).scalars().first()


def _series(zone_id, metric: str, days: int = 30, end: date | None = None):
    end = end or date.today()
    start = end - timedelta(days=days)
    return (
        db.session.execute(
            db.select(ZoneMetric.metric_date, ZoneMetric.value)
            .where(
                ZoneMetric.zone_id == zone_id,
                ZoneMetric.metric == metric,
                ZoneMetric.metric_date >= start,
                ZoneMetric.metric_date <= end,
            )
            .order_by(ZoneMetric.metric_date)
        )
        .all()
    )


def _clim_ref(zone_id, metric: str, month: int, days: int = 1500):
    """Median of `metric` for the given calendar month over ~13 months of history.

    Used so winter senescence is not misread as drought stress.
    """
    rows = _series(zone_id, metric, days=days)
    vals = [v for d, v in rows if d.month == month]
    return statistics.median(vals) if vals else None


def compute_zone_score(zone: Zone, ref_date: date | None = None) -> dict:
    """Return {health_score, risk_fire, risk_drought, details} for a zone."""
    ref_date = ref_date or date.today()
    parcel_zone = Zone.query.filter_by(code="PARCELLE").first()

    ndvi = _latest_metric(zone.id, "ndvi", ref_date)
    ndmi = _latest_metric(zone.id, "ndmi", ref_date)
    # weather lives on the PARCELLE zone
    weather_zone_id = parcel_zone.id if parcel_zone else zone.id
    temp = _latest_metric(weather_zone_id, "temp_c", ref_date)
    humidity = _latest_metric(weather_zone_id, "humidity_pct", ref_date)
    wind = _latest_metric(weather_zone_id, "wind_kmh", ref_date)
    precip_series = _series(weather_zone_id, "precip_mm", days=30, end=ref_date)

    dry_days = 0
    for _, v in reversed(precip_series):
        if v < 1.0:
            dry_days += 1
        else:
            break

    # --- risk drought (0-100) ---
    # NDVI/NDMI stress is measured as a DEFICIT vs the same-calendar-month
    # climatology (~13 months), not against absolute thresholds — otherwise
    # normal winter senescence is misreported as drought.
    drought = 0.0
    factors = {}

    def deficit(metric_row, weight):
        if not metric_row:
            return
        ref = _clim_ref(zone.id, metric_row.metric, metric_row.metric_date.month)
        if ref is None:
            return
        # denominator floored: winter NDMI climatology ~0 would explode the ratio
        d = min(1.0, max(0.0, (ref - metric_row.value) / max(ref, 0.05)))
        factors[f"{metric_row.metric}_deficit"] = round(d, 3)
        factors[f"{metric_row.metric}_clim"] = round(ref, 4)
        return d * weight

    drought += deficit(ndmi, 40) or 0.0
    drought += deficit(ndvi, 30) or 0.0
    if dry_days:
        factors["dry_days"] = dry_days
        drought += min(30.0, dry_days * 1.5)
    risk_drought = min(100.0, drought)

    # --- risk fire (0-100) ---
    fire = 0.0
    if temp:
        factors["temp_c"] = temp.value
        fire += max(0.0, (temp.value - 25.0) / (THRESHOLDS["temp_fire"] - 25.0)) * 25
    if humidity:
        factors["humidity_pct"] = humidity.value
        fire += max(0.0, (THRESHOLDS["humidity_fire"] - humidity.value) / THRESHOLDS["humidity_fire"]) * 25
    if wind:
        factors["wind_kmh"] = wind.value
        fire += max(0.0, (wind.value - 10.0) / (THRESHOLDS["wind_fire"] - 10.0)) * 20
    if dry_days:
        fire += min(30.0, dry_days * 2.0)
    risk_fire = min(100.0, fire)

    def level(score):
        if score >= 70:
            return "critical"
        if score >= 50:
            return "high"
        if score >= 30:
            return "moderate"
        return "low"

    health = max(0.0, 100.0 - 0.5 * risk_drought - 0.5 * risk_fire)
    return {
        "health_score": round(health, 1),
        "risk_fire": round(risk_fire, 1),
        "risk_drought": round(risk_drought, 1),
        "risk_level": level(max(risk_fire, risk_drought)),
        "factors": factors,
        "ref_date": ref_date.isoformat(),
    }


def _dedup_key(zone_id, alert_type: AlertType, ref_date: date) -> str:
    return f"{zone_id}:{alert_type.value}:{ref_date.isocalendar().year}-W{ref_date.isocalendar().week:02d}"


def maybe_create_alert(zone: Zone, alert_type: AlertType, severity: AlertSeverity,
                       title: str, explanation: dict, ref_date: date):
    key = _dedup_key(zone.id, alert_type, ref_date)
    exists = Alert.query.filter_by(dedup_key=key).first()
    if exists:
        return None
    alert = Alert(
        id=uuid.uuid4(),
        zone_id=zone.id,
        alert_type=alert_type,
        severity=severity,
        title=title,
        explanation=explanation,
        dedup_key=key,
    )
    db.session.add(alert)
    return alert


def refresh_all(ref_date: date | None = None) -> dict:
    """Recompute scores + statuses for every zone; emit alerts when thresholds crossed."""
    ref_date = ref_date or date.today()
    zones = Zone.query.all()
    summary = {"zones": 0, "alerts_created": 0}

    for zone in zones:
        score = compute_zone_score(zone, ref_date)
        status = db.session.get(ZoneStatus, zone.id)
        if status is None:
            status = ZoneStatus(zone_id=zone.id)
            db.session.add(status)
        status.health_score = score["health_score"]
        status.risk_level = score["risk_level"]
        status.risk_fire = score["risk_fire"]
        status.risk_drought = score["risk_drought"]
        summary["zones"] += 1

        # Alert rules — fire risk high/critical, drought stress
        if score["risk_fire"] >= ALERT_FIRE_THRESHOLD:
            sev = (AlertSeverity.CRITICAL if score["risk_fire"] >= ALERT_CRITICAL_THRESHOLD
                   else AlertSeverity.HIGH)
            a = maybe_create_alert(
                zone, AlertType.FIRE_RISK, sev,
                f"Risque incendie {sev.value} — {zone.name}",
                {
                    "values": score["factors"],
                    "thresholds": {**THRESHOLDS, "alert_fire": ALERT_FIRE_THRESHOLD,
                                   "alert_drought": ALERT_DROUGHT_THRESHOLD,
                                   "alert_critical": ALERT_CRITICAL_THRESHOLD},
                    "contributions": {
                        "temp_c": "température",
                        "humidity_pct": "humidité",
                        "wind_kmh": "vent",
                        "dry_days": "jours sans pluie",
                    },
                    "scores": {"fire": score["risk_fire"], "drought": score["risk_drought"]},
                    "nature": "observed",
                },
                ref_date,
            )
            if a:
                summary["alerts_created"] += 1
        if score["risk_drought"] >= ALERT_DROUGHT_THRESHOLD:
            sev = (AlertSeverity.CRITICAL if score["risk_drought"] >= ALERT_CRITICAL_THRESHOLD
                   else AlertSeverity.HIGH)
            a = maybe_create_alert(
                zone, AlertType.DROUGHT_STRESS, sev,
                f"Stress hydrique {sev.value} — {zone.name}",
                {
                    "values": score["factors"],
                    "thresholds": {**THRESHOLDS, "alert_fire": ALERT_FIRE_THRESHOLD,
                                   "alert_drought": ALERT_DROUGHT_THRESHOLD,
                                   "alert_critical": ALERT_CRITICAL_THRESHOLD},
                    "scores": {"fire": score["risk_fire"], "drought": score["risk_drought"]},
                    "nature": "observed",
                },
                ref_date,
            )
            if a:
                summary["alerts_created"] += 1

    db.session.commit()
    return summary
