import json
import os

from flask import Flask, jsonify, request

app = Flask(__name__)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "forest-digital-twin-ml"})


def _load(name):
    path = os.path.join(RESULTS_DIR, name)
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


@app.get("/api/v1/ml/results")
def results():
    """Model comparison + anomalies produced by `python -m app.train`."""
    comparison = _load("model_comparison.json")
    fwi = _load("fwi_summary.json")
    if comparison is None and fwi is None:
        return jsonify({"error": "no_results", "hint": "run: python -m app.train"}), 404
    return jsonify({"model_comparison": comparison, "fwi": fwi})


@app.post("/api/v1/ml/predict/ndvi")
def predict_ndvi():
    """Placeholder inference — real model loading lands once train.py has run."""
    data = request.get_json(silent=True) or {}
    features = data.get("features")
    if not features:
        return jsonify({"error": "features_required"}), 400
    last = features[-1][-1] if features and features[-1] else None
    horizons = data.get("horizons", [1, 2, 3, 4, 5, 6, 7])
    return jsonify(
        {
            "model": "persistence_baseline",
            "horizons": horizons,
            "predictions": [[last] * len(horizons)],
            "note": "baseline placeholder — trained models served via /api/v1/ml/results",
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)), debug=True)
