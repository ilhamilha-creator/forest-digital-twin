"""DB access for the ML service — read-only on zone_metrics."""

import os

from sqlalchemy import create_engine, text

DATABASE_URL = os.environ.get(
    "ML_DATABASE_URL",
    os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg2://forest:forest@db:5432/forest_db",
    ),
)

engine = create_engine(DATABASE_URL)


def fetch_metrics() -> "pd.DataFrame":
    import pandas as pd

    sql = text(
        """
        SELECT z.code AS zone_code, m.zone_id, m.metric_date, m.metric, m.value,
               m.source, m.nature
        FROM zone_metrics m JOIN zones z ON z.id = m.zone_id
        ORDER BY m.metric_date
        """
    )
    with engine.connect() as conn:
        df = pd.read_sql(sql, conn)
    df["metric_date"] = pd.to_datetime(df["metric_date"])
    return df


def fetch_zones() -> "pd.DataFrame":
    import pandas as pd

    sql = text("SELECT id, code, name, area_ha FROM zones ORDER BY code")
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)
