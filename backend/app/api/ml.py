"""Proxy vers le service ML — le frontend ne parle qu'au backend."""

import os

import requests
from flask import Blueprint, Response, jsonify, request

bp = Blueprint("ml", __name__, url_prefix="/api/v1/ml")

ML_URL = os.environ.get("ML_SERVICE_URL", "http://ml:5001")


@bp.get("/results")
def results():
    try:
        r = requests.get(f"{ML_URL}/api/v1/ml/results", timeout=15)
    except requests.RequestException as e:
        return jsonify({"error": f"ml_unreachable: {e}"}), 502
    return Response(r.content, status=r.status_code, mimetype="application/json")


@bp.post("/predict/ndvi")
def predict():
    try:
        r = requests.post(
            f"{ML_URL}/api/v1/ml/predict/ndvi",
            json=request.get_json(silent=True) or {},
            timeout=30,
        )
    except requests.RequestException as e:
        return jsonify({"error": f"ml_unreachable: {e}"}), 502
    return Response(r.content, status=r.status_code, mimetype="application/json")
