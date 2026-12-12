"""Feature engineering — honest about interpolation.

NDVI is observed only on satellite overpass dates (~monthly best scenes).
For daily model input we linearly interpolate between observations and mark
those rows interpolated=True. Validation metrics are computed ONLY on dates
with observed NDVI (no leakage of interpolated targets).
"""

import numpy as np
import pandas as pd

WEATHER_METRICS = ["temp_c", "humidity_pct", "wind_kmh", "precip_mm"]


def build_panel(df: pd.DataFrame, zone_code: str) -> pd.DataFrame:
    """Daily panel for one zone: observed+interpolated NDVI, weather, calendar."""
    z = df[df.zone_code == zone_code]
    piv = z.pivot_table(
        index="metric_date", columns="metric", values="value", aggfunc="mean"
    ).sort_index()

    # NDVI daily interpolation between observations
    ndvi_obs = piv["ndvi"].dropna()
    if len(ndvi_obs) < 10:
        return pd.DataFrame()
    daily_idx = pd.date_range(ndvi_obs.index.min(), ndvi_obs.index.max(), freq="D")
    ndvi_daily = ndvi_obs.reindex(daily_idx).interpolate(method="time")
    ndvi_daily = ndvi_daily.ffill().bfill()

    panel = pd.DataFrame(index=daily_idx)
    panel["ndvi"] = ndvi_daily
    obs_dates = set(ndvi_obs.index)
    panel["ndvi_observed"] = panel.index.isin(obs_dates)
    panel["ndvi_interpolated"] = ~panel["ndvi_observed"]

    # weather is stored once on the PARCELLE zone (uniform documented value)
    wpiv = None
    if zone_code != "PARCELLE":
        wz = df[df.zone_code == "PARCELLE"]
        wpiv = wz.pivot_table(
            index="metric_date", columns="metric", values="value", aggfunc="mean"
        ).sort_index()

    for m in WEATHER_METRICS:
        src = piv[m] if m in piv else (wpiv[m] if wpiv is not None and m in wpiv else None)
        if src is not None:
            panel[m] = src.reindex(daily_idx).ffill().bfill()
        else:
            panel[m] = np.nan

    # calendar + derived
    panel["doy"] = panel.index.dayofyear
    panel["doy_sin"] = np.sin(2 * np.pi * panel["doy"] / 365.25)
    panel["doy_cos"] = np.cos(2 * np.pi * panel["doy"] / 365.25)
    panel["dry_days"] = (panel["precip_mm"].fillna(0) < 1.0).astype(int)
    # rolling dry spell
    spell = panel["dry_days"]
    panel["dry_spell"] = spell.groupby((spell != spell.shift()).cumsum()).cumsum() * spell

    # lags
    for col in ["ndvi", "temp_c", "humidity_pct", "wind_kmh", "precip_mm"]:
        for lag in (1, 2, 3, 7):
            panel[f"{col}_lag{lag}"] = panel[col].shift(lag)

    panel["target"] = panel["ndvi"].shift(-1)
    return panel.dropna()


FEATURES = [
    "ndvi_lag1", "ndvi_lag2", "ndvi_lag3", "ndvi_lag7",
    "temp_c", "humidity_pct", "wind_kmh", "precip_mm",
    "dry_spell", "doy_sin", "doy_cos",
    "temp_c_lag1", "humidity_pct_lag1", "precip_mm_lag7",
]
