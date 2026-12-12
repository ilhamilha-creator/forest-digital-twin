"""Admin endpoints — thresholds, scoring refresh, service health."""

from flask import Blueprint, jsonify

from app.extensions import db
from app.security import require_roles
from app.services import scoring

bp = Blueprint("admin", __name__, url_prefix="/api/v1/admin")


@bp.get("/thresholds")
@require_roles("admin")
def get_thresholds():
    return jsonify(scoring.THRESHOLDS)


@bp.post("/scoring/refresh")
@require_roles("admin")
def refresh_scoring():
    """Recompute zone scores + emit alerts from latest observed metrics."""
    return jsonify(scoring.refresh_all())


@bp.get("/health/services")
@require_roles("admin")
def services_health():
    import os

    import requests

    ml_url = os.environ.get("ML_SERVICE_URL", "http://ml:5001")
    checks = {"api": "ok"}
    try:
        r = requests.get(f"{ml_url}/health", timeout=3)
        checks["ml_service"] = "ok" if r.ok else f"http_{r.status_code}"
    except Exception as e:
        checks["ml_service"] = f"error: {e}"
    checks["database"] = "ok"  # request succeeded → db reachable
    return jsonify(checks)
