"""Rapports PDF — synthèse du jumeau (Phase 7).

GET /api/v1/reports/summary.pdf — génère un PDF avec :
KPIs du command center, alertes actives, top espèces GBIF,
top jours FWI (si le service ML a produit des résultats).
"""

import io
import os
from datetime import datetime, timezone

import requests
from flask import Blueprint, Response, jsonify
from sqlalchemy import func

from app.extensions import db
from app.models.alerts import Alert
from app.models.iot import BiodiversityObservation

bp = Blueprint("reports", __name__, url_prefix="/api/v1/reports")

ML_URL = os.environ.get("ML_SERVICE_URL", "http://ml:5001")


def _command_center():
    """KPIs du scoring — même source que /command-center."""
    from app.models.alerts import AlertStatus
    from app.models.geo import ZoneStatus

    _ACTIVE = [AlertStatus.NEW, AlertStatus.ACKNOWLEDGED, AlertStatus.IN_PROGRESS]
    rows = ZoneStatus.query.all()
    active = Alert.query.filter(Alert.status.in_(_ACTIVE)).count()
    return {
        "kpis": {
            "health_score": round(sum(r.health_score or 0 for r in rows) / max(len(rows), 1), 1),
            "fire_risk_max": max((r.risk_fire or 0 for r in rows), default=0),
            "drought_risk_max": max((r.risk_drought or 0 for r in rows), default=0),
            "active_alerts": active,
        }
    }


def _ml_results():
    try:
        r = requests.get(f"{ML_URL}/api/v1/ml/results", timeout=10)
        return r.json() if r.ok else None
    except Exception:
        return None


def _build_pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet

    cc = _command_center() or {}
    ml = _ml_results() or {}
    kpis = cc.get("kpis", {})
    from app.models.alerts import AlertStatus as _AS

    alerts = (
        Alert.query.filter(Alert.status.in_([_AS.NEW, _AS.ACKNOWLEDGED, _AS.IN_PROGRESS]))
        .order_by(Alert.triggered_at.desc().nullslast())
        .limit(10)
        .all()
    )
    species_count = (
        db.session.query(func.count(func.distinct(BiodiversityObservation.species)))
        .filter(BiodiversityObservation.species.isnot(None))
        .scalar()
        or 0
    )
    obs_count = db.session.query(func.count(BiodiversityObservation.id)).scalar() or 0

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Forest Digital Twin — Rapport de synthèse", styles["Title"]),
        Paragraph(
            f"Parcelle Nord-Rif A1 · généré le {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph("Indicateurs clés", styles["Heading2"]),
    ]

    kpi_rows = [
        ["Santé moyenne", str(kpis.get("health_score", "—"))],
        ["Risque incendie max", str(kpis.get("fire_risk_max", "—"))],
        ["Risque sécheresse max", str(kpis.get("drought_risk_max", "—"))],
        ["Alertes actives", str(kpis.get("active_alerts", "—"))],
        ["Observations GBIF", f"{obs_count} ({species_count} espèces)"],
    ]
    t = Table(kpi_rows, colWidths=[8 * cm, 6 * cm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("FONT", (0, 0), (-1, -1), "Helvetica", 10)]))
    story += [t, Spacer(1, 12)]

    story.append(Paragraph("Alertes actives", styles["Heading2"]))
    if alerts:
        rows = [["Type", "Sévérité", "Statut", "Déclenchée le"]]
        for a in alerts:
            rows.append([a.alert_type.value, a.severity.value, a.status.value, str(a.triggered_at or "—")[:10]])
        at = Table(rows, colWidths=[4 * cm, 2.5 * cm, 3 * cm, 4.5 * cm])
        at.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
        story.append(at)
    else:
        story.append(Paragraph("Aucune alerte active.", styles["Normal"]))
    story.append(Spacer(1, 12))

    fwi = (ml.get("fwi") or {})
    if fwi.get("top_days"):
        story.append(Paragraph("Jours les plus critiques — FWI (CFFDRS)", styles["Heading2"]))
        rows = [["Date", "FWI", "ISI", "BUI"]]
        for r in fwi["top_days"][:10]:
            rows.append([r["date"], f'{r["fwi"]:.2f}', f'{r["isi"]:.2f}', f'{r["bui"]:.2f}'])
        ft = Table(rows, colWidths=[4 * cm, 3 * cm, 3 * cm, 3 * cm])
        ft.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
        story.append(ft)
        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                "Note : les capteurs IoT affichés dans l'application sont SIMULÉS. "
                "Les indices satellite proviennent de Sentinel-2 L2A et la météo d'Open-Meteo.",
                styles["Italic"],
            )
        )

    doc.build(story)
    return buf.getvalue()


@bp.get("/summary.pdf")
def summary_pdf():
    pdf = _build_pdf()
    return Response(
        pdf,
        mimetype="application/pdf",
        headers={"Content-Disposition": "attachment; filename=rapport-parcelle-nord-rif.pdf"},
    )
