"""Canadian Forest Fire Weather Index (FWI) — transparent reference.

Uses the reference CFFDRS implementation (`cffdrs-fire`, Van Wagner 1987 /
CFS). Daily chaining: FFMC → DMC → DC → ISI → BUI → FWI (+DSR).

Documented simplifications:
- Startup codes fixed at FFMC=85, DMC=15, DC=15 (spring-equivalent);
  overwintering restart via startupDC is not applied — noted in output.
- lat_adjust=True applies the 30N day-length table (parcel ~35°N).
"""

import numpy as np
import pandas as pd

from cffdrs.cffwis import (
    dailyBUI,
    dailyDC,
    dailyDMC,
    dailyDSR,
    dailyFFMC,
    dailyFWI,
    dailyISI,
)

LAT = 35.22
FFMC0, DMC0, DC0 = 85.0, 15.0, 15.0


def fwi_daily(temp, rh, wind, precip, months, lat=LAT):
    """Daily FWI series. Inputs: array-like aligned daily series.

    Returns DataFrame indexed like input with ffmc/dmc/dc/isi/bui/fwi/dsr.
    """
    temp = np.asarray(temp, float)
    rh = np.asarray(rh, float)
    wind = np.asarray(wind, float)
    precip = np.asarray(precip, float)
    months = np.asarray(months, int)
    n = len(temp)

    ffmc, dmc, dc = FFMC0, DMC0, DC0
    rows = []
    for i in range(n):
        t, h, w, p, m = temp[i], rh[i], wind[i], precip[i], int(months[i])
        if not np.isfinite(t) or not np.isfinite(h) or not np.isfinite(w) or not np.isfinite(p):
            rows.append(dict(ffmc=np.nan, dmc=np.nan, dc=np.nan, isi=np.nan, bui=np.nan, fwi=np.nan, dsr=np.nan))
            continue
        ffmc = float(dailyFFMC(ffmc, t, h, w, p))
        dmc = float(dailyDMC(dmc, t, h, p, m, lat=lat, lat_adjust=True))
        dc = float(dailyDC(dc, t, p, m, lat=lat, lat_adjust=True))
        isi = float(dailyISI(w, ffmc))
        bui = float(dailyBUI(dmc, dc))
        fwi = float(dailyFWI(isi, bui))
        dsr = float(dailyDSR(fwi))
        rows.append(dict(ffmc=ffmc, dmc=dmc, dc=dc, isi=isi, bui=bui, fwi=fwi, dsr=dsr))

    return pd.DataFrame(rows, index=pd.RangeIndex(n))
