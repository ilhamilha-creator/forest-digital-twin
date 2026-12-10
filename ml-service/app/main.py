import os

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "forest-digital-twin-ml"})


@app.post("/api/v1/ml/predict/ndvi")
def predict_ndvi():
    """Placeholder — real LSTM inference lands in Phase 4.
    Accepts {"features": [[...], ...]} and returns predictions per horizon."""
    data = request.get_json(silent=True) or {}
    features = data.get("features")
    if not features:
        return jsonify({"error": "features_required"}), 400
    # Persistence baseline placeholder (honest: no model trained yet)
    last = features[-1][-1] if features and features[-1] else None
    horizons = data.get("horizons", [1, 2, 3, 4, 5, 6, 7])
    return jsonify(
        {
            "model": "persistence_baseline",
            "horizons": horizons,
            "predictions": [[last] * len(horizons)],
            "note": "baseline placeholder — LSTM comparison arrives in Phase 4",
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)), debug=True)
