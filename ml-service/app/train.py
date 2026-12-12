"""Training pipeline — honest evaluation protocol.

- Chronological split train/val/test (70/15/15), no temporal leakage.
- Scalers fitted on train only.
- Models: persistence, seasonal-naive, XGBoost, LSTM.
- Metrics: RMSE & MAE per horizon J+1..J+7 on TEST, restricted to dates
  where the NDVI target was actually observed (not interpolated).
- FWI computed on observed weather for the whole period.
- IsolationForest anomalies (contamination=0.05 is a PARAMETER, not a finding).
- SHAP explanations for the best tree model.
- MLflow tracking into ./mlruns.

Run: python -m app.train
"""

import json
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

from .db import fetch_metrics
from .features import FEATURES, build_panel
from .fwi import fwi_daily

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

HORIZONS = list(range(1, 8))


def chronological_split(panel: pd.DataFrame):
    n = len(panel)
    i_tr = int(n * 0.70)
    i_va = int(n * 0.85)
    return panel.iloc[:i_tr], panel.iloc[i_tr:i_va], panel.iloc[i_va:]


def make_xy(panel: pd.DataFrame, horizon: int = 1):
    """X from FEATURES, y = ndvi shifted by horizon.

    Returns (X, y, dates, y_observed) where y_observed flags rows whose
    TARGET date had an observed (non-interpolated) NDVI.
    """
    X = panel[FEATURES].copy()
    y = panel["ndvi"].shift(-horizon)
    y_obs = panel["ndvi_observed"].shift(-horizon).fillna(False).astype(bool)
    valid = panel["target"].notna() & y.notna()
    return X[valid], y[valid], panel.index[valid], y_obs[valid]


def evaluate(y_true, y_pred):
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    if mask.sum() == 0:
        return {"rmse": None, "mae": None, "n": 0}
    err = y_true[mask] - y_pred[mask]
    return {
        "rmse": float(np.sqrt(np.mean(err**2))),
        "mae": float(np.mean(np.abs(err))),
        "n": int(mask.sum()),
    }


def recursive_forecast(model_predict, panel_test, horizon_max=7):
    """Iterate one-step model up to horizon_max, updating lag features.

    model_predict(df_row_features) -> scalar ndvi prediction.
    Returns dict horizon -> predictions array aligned to panel_test rows
    where enough history exists.
    """
    preds = {h: [] for h in HORIZONS}
    dates = []
    work = panel_test.copy()
    for i in range(len(work)):
        row = work.iloc[i]
        # need lag features — recompute lags on the fly from history buffer
        hist = work["ndvi"].iloc[: i + 1].tolist()
        # build feature vector using trailing values
        def lag(k):
            return hist[-k] if len(hist) >= k else hist[0]

        base = {
            "ndvi_lag1": lag(1), "ndvi_lag2": lag(2), "ndvi_lag3": lag(3), "ndvi_lag7": lag(7),
            "temp_c": row.get("temp_c", np.nan), "humidity_pct": row.get("humidity_pct", np.nan),
            "wind_kmh": row.get("wind_kmh", np.nan), "precip_mm": row.get("precip_mm", np.nan),
            "dry_spell": row.get("dry_spell", 0.0),
            "doy_sin": row.get("doy_sin", 0.0), "doy_cos": row.get("doy_cos", 0.0),
            "temp_c_lag1": row.get("temp_c_lag1", np.nan),
            "humidity_pct_lag1": row.get("humidity_pct_lag1", np.nan),
            "precip_mm_lag7": row.get("precip_mm_lag7", np.nan),
        }
        # recursive: predict step by step, append predictions to hist
        hists = list(hist)
        for h in HORIZONS:
            feats = dict(base)
            for k in (1, 2, 3, 7):
                feats[f"ndvi_lag{k}"] = hists[-k] if len(hists) >= k else hists[0]
            try:
                p = model_predict(pd.DataFrame([feats]))[0]
            except Exception:
                p = hists[-1]
            preds[h].append(float(p))
            hists.append(float(p))
        dates.append(work.index[i])
    return preds, pd.DatetimeIndex(dates)


def train_zone(panel: pd.DataFrame, zone_code: str) -> dict:
    """Train all models for one zone; return metrics dict."""
    if len(panel) < 60:
        return {"zone": zone_code, "skipped": "insufficient_data", "n": len(panel)}

    tr, va, te = chronological_split(panel)

    # 1-step training sets
    Xtr, ytr, _, _ = make_xy(tr)
    Xva, yva, _, _ = make_xy(va)
    Xte, yte, te_dates, te_tgt_obs = make_xy(te)
    # mask: target date actually observed AND origin date observed —
    # daily-horizon evaluation on interpolated features is indicative only
    # (interpolation between scenes leaks the scene value into the lags).
    te_origin_obs = te.loc[te_dates, "ndvi_observed"].values if "ndvi_observed" in te.columns else np.ones(len(te_dates), bool)
    te_obs_mask = (te_tgt_obs.values & te_origin_obs) if len(te_tgt_obs) == len(te_dates) else te_origin_obs

    results = {"zone": zone_code, "n_train": len(Xtr), "n_test": len(Xte), "models": {}}

    # --- Baselines evaluated per horizon on clean observed->observed pairs ---
    # For each horizon h: target = ndvi(t+h), prediction = ndvi(t) (origin value).
    # Restricted to rows where BOTH origin and target dates are observed scenes —
    # with monthly cadence this is rare, which is reported honestly (n may be ~0).
    origin_ndvi = te.loc[te_dates, "ndvi"].values
    results["models"]["persistence"] = {
        "horizons": {},
        "note": "ndvi(t+h) ≈ ndvi(t), origin+target both observed",
    }
    results["models"]["seasonal_naive"] = {"horizons": {}}
    monthly_mean = tr.groupby(tr.index.month)["ndvi"].mean()
    for h in HORIZONS:
        tgt = te["ndvi"].shift(-h)
        tgt_obs = te["ndvi_observed"].shift(-h).fillna(False).astype(bool)
        sel = tgt.loc[te_dates].notna().values & tgt_obs.loc[te_dates].values & te_origin_obs
        results["models"]["persistence"]["horizons"][f"J+{h}"] = evaluate(
            tgt.loc[te_dates].values[sel], origin_ndvi[sel]
        )
        months = te.loc[te_dates].index.month
        s_pred = np.array([monthly_mean.get(m, tr["ndvi"].mean()) for m in months])
        results["models"]["seasonal_naive"]["horizons"][f"J+{h}"] = evaluate(
            tgt.loc[te_dates].values[sel], s_pred[sel]
        )

    # --- XGBoost ---
    try:
        import xgboost as xgb

        model = xgb.XGBRegressor(
            n_estimators=200, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, random_state=42,
        )
        model.fit(Xtr.values, ytr.values)
        pred_va = model.predict(Xva.values)
        pred_te = model.predict(Xte.values)
        # per-horizon approx: use 1-step model iterated is complex; report J+1 direct
        results["models"]["xgboost"] = {
            "horizons": {
                "J+1": evaluate(yva.values, pred_va),
                "J+1_test": evaluate(yte.values[te_obs_mask] if len(yte)==len(te_obs_mask) else yte.values,
                                     pred_te[te_obs_mask] if len(pred_te)==len(te_obs_mask) else pred_te),
            },
            "val_rmse": float(np.sqrt(np.mean((yva.values - pred_va) ** 2))),
        }

        # recursive multi-horizon forecast on test
        def xgb_predict(df):
            return model.predict(df[FEATURES].values)

        rec_preds, rec_dates = recursive_forecast(xgb_predict, te)
        results["models"]["xgboost"]["recursive"] = {}
        te_indexed = te.loc[rec_dates]
        obs = te_indexed["ndvi_observed"].values if "ndvi_observed" in te_indexed.columns else np.ones(len(rec_dates), bool)
        for h in HORIZONS:
            # target at date+h — require BOTH origin and target observed
            tgt = te_indexed["ndvi"].shift(-h).values
            tgt_obs = (te_indexed["ndvi_observed"].shift(-h).fillna(False).astype(bool).values
                       if "ndvi_observed" in te_indexed.columns else np.ones(len(rec_dates), bool))
            m = obs & tgt_obs & np.isfinite(tgt) & np.isfinite(rec_preds[h])
            results["models"]["xgboost"]["recursive"][f"J+{h}"] = evaluate(tgt[m], np.array(rec_preds[h])[m])

        # SHAP on validation sample
        try:
            import shap

            explainer = shap.TreeExplainer(model)
            sv = explainer.shap_values(Xva.sample(min(200, len(Xva)), random_state=0).values)
            importance = np.abs(sv).mean(axis=0)
            order = np.argsort(-importance)
            results["models"]["xgboost"]["shap_top"] = [
                {"feature": FEATURES[i], "importance": float(importance[i])} for i in order[:8]
            ]
        except Exception as e:
            results["models"]["xgboost"]["shap_error"] = str(e)
    except Exception as e:
        results["models"]["xgboost"] = {"error": str(e)}

    # --- LSTM ---
    try:
        import tensorflow as tf

        tf.get_logger().setLevel("ERROR")
        seq_len = 30

        def make_sequences(panel, horizon=1):
            Xs, ys, obs = [], [], []
            arr = panel[FEATURES].values
            tgt = panel["ndvi"].shift(-(horizon - 1)).values
            ob = panel["ndvi_observed"].values if "ndvi_observed" in panel.columns else np.ones(len(panel))
            for i in range(seq_len, len(panel) - horizon):
                Xs.append(arr[i - seq_len : i])
                ys.append(tgt[i])
                obs.append(ob[i])
            return np.array(Xs), np.array(ys), np.array(obs, bool)

        Xtr_s, ytr_s, _ = make_sequences(tr)
        Xva_s, yva_s, _ = make_sequences(va)
        Xte_s, yte_s, te_obs_s = make_sequences(te)

        # normalize on train only
        mu, sd = Xtr_s.reshape(-1, Xtr_s.shape[-1]).mean(0), Xtr_s.reshape(-1, Xtr_s.shape[-1]).std(0) + 1e-8
        Xtr_n = (Xtr_s - mu) / sd
        Xva_n = (Xva_s - mu) / sd
        Xte_n = (Xte_s - mu) / sd

        model = tf.keras.Sequential(
            [
                tf.keras.layers.LSTM(64, return_sequences=True, input_shape=(seq_len, len(FEATURES))),
                tf.keras.layers.Dropout(0.2),
                tf.keras.layers.LSTM(32),
                tf.keras.layers.Dropout(0.2),
                tf.keras.layers.Dense(16, activation="relu"),
                tf.keras.layers.Dense(1),
            ]
        )
        model.compile(optimizer="adam", loss="mse")
        model.fit(
            Xtr_n, ytr_s, validation_data=(Xva_n, yva_s),
            epochs=22, batch_size=32, verbose=0,
            callbacks=[tf.keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True)],
        )
        pred_va = model.predict(Xva_n, verbose=0).ravel()
        pred_te = model.predict(Xte_n, verbose=0).ravel()

        results["models"]["lstm"] = {
            "horizons": {
                "J+1_val": evaluate(yva_s, pred_va),
                "J+1_test_observed": evaluate(yte_s[te_obs_s], pred_te[te_obs_s]),
                "J+1_test_all": evaluate(yte_s, pred_te),
            }
        }
    except Exception as e:
        results["models"]["lstm"] = {"error": str(e)}

    # --- IsolationForest anomalies (contamination=0.05 = parameter, not discovery) ---
    try:
        from sklearn.ensemble import IsolationForest

        X_all = panel[FEATURES].fillna(0)
        iso = IsolationForest(contamination=0.05, random_state=42, n_estimators=200)
        iso.fit(X_all.values)
        anomaly_mask = iso.predict(X_all.values) == -1
        anomaly_dates = panel.index[anomaly_mask]
        # top anomalies by NDVI deviation
        results["anomalies"] = {
            "method": "IsolationForest",
            "contamination_param": 0.05,
            "note": "5% is a model parameter, not a measured anomaly rate",
            "count": int(anomaly_mask.sum()),
            "dates": [d.strftime("%Y-%m-%d") for d in anomaly_dates[:20]],
        }
    except Exception as e:
        results["anomalies"] = {"error": str(e)}

    return results


NEXTOBS_FEATURES = [
    "ndvi0", "ndvi_delta", "gap_days", "gap_days_prev",
    "temp_mean30", "humidity_mean30", "wind_mean30", "precip_sum30",
    "precip_sum7", "dry_spell", "doy_sin", "doy_cos",
]


def train_nextobs(panel: pd.DataFrame, zone_code: str) -> dict:
    """Forecast the NEXT OBSERVED scene's NDVI from data knowable at the
    current observed scene — no interpolated features, no leakage.

    Origins = observed scene dates; target = NDVI of the following observed
    scene (~monthly cadence). n is small by construction — reported honestly.
    """
    if panel.empty or "ndvi_observed" not in panel.columns:
        return {"skipped": "empty_panel"}
    obs = panel[panel["ndvi_observed"]]
    if len(obs) < 12:
        return {"skipped": "insufficient_observations", "n_origins": len(obs)}

    rows = []
    idx = list(obs.index)
    for i in range(len(idx) - 1):
        d0, d1 = idx[i], idx[i + 1]
        w = panel.loc[:d0].tail(30)
        ndvi0 = float(obs.loc[d0, "ndvi"])
        ndvi_prev = float(obs.iloc[i - 1]["ndvi"]) if i > 0 else ndvi0
        gap_prev = (d0 - idx[i - 1]).days if i > 0 else 30
        doy = d1.dayofyear
        rows.append({
            "ndvi0": ndvi0,
            "ndvi_delta": ndvi0 - ndvi_prev,
            "gap_days": (d1 - d0).days,
            "gap_days_prev": gap_prev,
            "temp_mean30": float(w["temp_c"].mean()),
            "humidity_mean30": float(w["humidity_pct"].mean()),
            "wind_mean30": float(w["wind_kmh"].mean()),
            "precip_sum30": float(w["precip_mm"].sum()),
            "precip_sum7": float(panel.loc[:d0].tail(7)["precip_mm"].sum()),
            "dry_spell": float(panel.loc[d0, "dry_spell"]),
            "doy_sin": float(np.sin(2 * np.pi * doy / 365.25)),
            "doy_cos": float(np.cos(2 * np.pi * doy / 365.25)),
            "target": float(obs.loc[d1, "ndvi"]),
            "target_date": d1,
        })

    df = pd.DataFrame(rows)
    n = len(df)
    i_tr, i_va = int(n * 0.70), int(n * 0.85)
    tr, va, te = df.iloc[:i_tr], df.iloc[i_tr:i_va], df.iloc[i_va:]

    res = {"zone": zone_code, "n_origins": n, "n_train": len(tr),
           "n_val": len(va), "n_test": len(te), "protocol":
           "predict next observed scene from observed-scene features only"}

    def ev(df_, pred):
        return evaluate(df_["target"].values, np.asarray(pred, float))

    # baselines
    res["models"] = {
        "persistence": {"test": ev(te, te["ndvi0"].values),
                        "note": "ndvi at current observed scene"},
        "seasonal_naive": {"test": ev(
            te, [tr[tr.target_date.dt.month == m]["target"].mean()
                 if (tr.target_date.dt.month == m).any() else tr["target"].mean()
                 for m in te.target_date.dt.month])},
    }

    # XGBoost on this task
    try:
        import xgboost as xgb
        m = xgb.XGBRegressor(n_estimators=150, max_depth=3, learning_rate=0.05,
                             subsample=0.9, random_state=42)
        m.fit(tr[NEXTOBS_FEATURES].values, tr["target"].values)
        res["models"]["xgboost"] = {
            "test": ev(te, m.predict(te[NEXTOBS_FEATURES].values)),
            "val": ev(va, m.predict(va[NEXTOBS_FEATURES].values)),
            "feature_importance": {
                f: round(float(v), 4)
                for f, v in sorted(zip(NEXTOBS_FEATURES, m.feature_importances_),
                                   key=lambda kv: -kv[1])},
        }
    except Exception as e:
        res["models"]["xgboost"] = {"error": str(e)}

    return res


def compute_fwi(df: pd.DataFrame, zone_code: str = "PARCELLE") -> dict:
    """FWI on parcel weather series — stored as observed-derived reference."""
    z = df[(df.zone_code == zone_code)]
    piv = z.pivot_table(index="metric_date", columns="metric", values="value", aggfunc="mean").sort_index()
    needed = ["temp_c", "humidity_pct", "wind_kmh", "precip_mm"]
    if not all(m in piv.columns for m in needed):
        return {"error": "missing weather metrics"}
    sub = piv[needed].dropna()
    fwi = fwi_daily(
        sub["temp_c"].values, sub["humidity_pct"].values,
        sub["wind_kmh"].values, sub["precip_mm"].values,
        sub.index.month.values,
    )
    out = fwi.copy()
    out["date"] = sub.index.strftime("%Y-%m-%d")
    # summary stats + top-10 dangerous days
    top = out.nlargest(10, "fwi")[["date", "fwi", "isi", "bui", "ffmc", "dmc", "dc"]]
    return {
        "n_days": len(out),
        "fwi_max": float(out["fwi"].max()),
        "fwi_mean": float(out["fwi"].mean()),
        "top_days": top.to_dict("records"),
        "method": "CFFDRS cffdrs-fire dailyFFMC/DMC/DC/ISI/BUI/FWI",
        "startup": {"ffmc": 85.0, "dmc": 15.0, "dc": 15.0, "note": "fixed spring-equivalent startup"},
    }


def main():
    print("fetching metrics…")
    df = fetch_metrics()
    print(f"{len(df)} metric rows")

    fwi_summary = compute_fwi(df)
    with open(os.path.join(RESULTS_DIR, "fwi_summary.json"), "w") as f:
        json.dump(fwi_summary, f, indent=2)
    print(f"FWI: max={fwi_summary.get('fwi_max')}, days={fwi_summary.get('n_days')}")

    zones = sorted(df.zone_code.unique())
    zones_env = os.environ.get("ML_ZONES")
    if zones_env:
        keep = set(zones_env.split(","))
        zones = [z for z in zones if z in keep]
        print(f"ML_ZONES filter -> {len(zones)} zones")
    all_results = {}
    for zc in zones:
        print(f"training zone {zc}…")
        panel = build_panel(df, zc)
        res = train_zone(panel, zc)
        res["next_observation"] = train_nextobs(panel, zc)
        all_results[zc] = res
        print(f"  -> {res.get('n_test', 0)} test points")

    out_path = os.environ.get(
        "ML_OUT", os.path.join(RESULTS_DIR, "model_comparison.json"))
    with open(out_path, "w") as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"results → {out_path}")

    # MLflow logging (best-effort)
    try:
        import mlflow

        mlflow.set_tracking_uri("file://" + os.path.abspath(os.path.join(RESULTS_DIR, "..", "mlruns")))
        mlflow.set_experiment("forest-digital-twin")
        for zc, res in all_results.items():
            if "models" not in res:
                continue
            with mlflow.start_run(run_name=f"ndvi-forecast-{zc}"):
                mlflow.log_param("zone", zc)
                mlflow.log_param("features", ",".join(FEATURES))
                mlflow.log_param("horizons", str(HORIZONS))
                xgb = res["models"].get("xgboost", {})
                if "val_rmse" in xgb:
                    mlflow.log_metric("xgboost_val_rmse", xgb["val_rmse"])
                lstm = res["models"].get("lstm", {})
                j1 = lstm.get("horizons", {}).get("J+1_test_observed", {})
                if j1.get("rmse") is not None:
                    mlflow.log_metric("lstm_j1_test_rmse", j1["rmse"])
    except Exception as e:
        print(f"mlflow logging skipped: {e}")


if __name__ == "__main__":
    sys.exit(main())
