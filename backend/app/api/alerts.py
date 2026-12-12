"""Alerts API — lifecycle management with full action history."""

import uuid as _uuid
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models.alerts import Alert, AlertAction, AlertStatus
from app.security import require_roles

bp = Blueprint("alerts", __name__, url_prefix="/api/v1/alerts")

VALID_TRANSITIONS = {
    AlertStatus.NEW: {AlertStatus.ACKNOWLEDGED, AlertStatus.FALSE_POSITIVE},
    AlertStatus.ACKNOWLEDGED: {AlertStatus.IN_PROGRESS, AlertStatus.FALSE_POSITIVE},
    AlertStatus.IN_PROGRESS: {AlertStatus.RESOLVED, AlertStatus.FALSE_POSITIVE},
    AlertStatus.RESOLVED: set(),
    AlertStatus.FALSE_POSITIVE: set(),
}


def _serialize(a: Alert, zone_code: str | None = None):
    return {
        "id": str(a.id),
        "zone_id": str(a.zone_id),
        "zone_code": zone_code,
        "type": a.alert_type.value,
        "severity": a.severity.value,
        "status": a.status.value,
        "title": a.title,
        "explanation": a.explanation,
        "triggered_at": a.triggered_at.isoformat() if a.triggered_at else None,
        "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
    }


@bp.get("")
def list_alerts():
    status = request.args.get("status")
    severity = request.args.get("severity")
    q = db.select(Alert)
    if status:
        try:
            q = q.where(Alert.status == AlertStatus(status))
        except ValueError:
            return jsonify({"error": "invalid_status"}), 400
    if severity:
        try:
            from app.models.alerts import AlertSeverity

            q = q.where(Alert.severity == AlertSeverity(severity))
        except ValueError:
            return jsonify({"error": "invalid_severity"}), 400
    q = q.order_by(Alert.triggered_at.desc()).limit(200)

    from app.models.geo import Zone

    alerts = db.session.execute(q).scalars().all()
    zone_codes = {
        str(z.id): z.code
        for z in Zone.query.filter(
            Zone.id.in_({a.zone_id for a in alerts})
        ).all()
    } if alerts else {}
    return jsonify([_serialize(a, zone_codes.get(str(a.zone_id))) for a in alerts])


@bp.get("/<alert_id>")
def alert_detail(alert_id):
    try:
        aid = _uuid.UUID(alert_id)
    except ValueError:
        return jsonify({"error": "invalid_alert_id"}), 400
    alert = db.session.get(Alert, aid)
    if alert is None:
        return jsonify({"error": "alert_not_found"}), 404

    actions = (
        db.session.execute(
            db.select(AlertAction)
            .where(AlertAction.alert_id == aid)
            .order_by(AlertAction.created_at)
        )
        .scalars()
        .all()
    )
    from app.models.geo import Zone

    zone = db.session.get(Zone, alert.zone_id)
    return jsonify(
        {
            **_serialize(alert, zone.code if zone else None),
            "actions": [
                {
                    "action": x.action,
                    "actor": x.actor,
                    "note": x.note,
                    "created_at": x.created_at.isoformat(),
                }
                for x in actions
            ],
        }
    )


@bp.post("/<alert_id>/transition")
@require_roles("admin", "agent")
def transition(alert_id):
    """Move an alert through its lifecycle; history is append-only."""
    try:
        aid = _uuid.UUID(alert_id)
    except ValueError:
        return jsonify({"error": "invalid_alert_id"}), 400
    alert = db.session.get(Alert, aid)
    if alert is None:
        return jsonify({"error": "alert_not_found"}), 404

    data = request.get_json(silent=True) or {}
    try:
        new_status = AlertStatus(data.get("status", ""))
    except ValueError:
        return jsonify({"error": "invalid_status"}), 400

    allowed = VALID_TRANSITIONS.get(alert.status, set())
    if new_status not in allowed:
        return jsonify(
            {"error": "invalid_transition", "from": alert.status.value, "to": new_status.value}
        ), 409

    actor = data.get("actor", "unknown")
    note = data.get("note")

    db.session.add(
        AlertAction(alert_id=aid, action=new_status.value, actor=actor, note=note)
    )
    alert.status = new_status
    if new_status in (AlertStatus.RESOLVED, AlertStatus.FALSE_POSITIVE):
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolved_by = actor
    db.session.commit()
    return jsonify(_serialize(alert))
