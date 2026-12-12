"""IoT simulator — publishes realistic sensor readings over MQTT.

SIMULATED DATA. Every payload carries "simulated": true. Values are generated
from the same weather series ingested from Open-Meteo plus diurnal noise, so
they stay plausible for the Rif parcel. Run:

    python -m app.pipeline.iot_sim --interval 10 --once   # one burst
    python -m app.pipeline.iot_sim --interval 30          # continuous
"""

import argparse
import json
import math
import os
import random
import time
import uuid
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
import requests

from app import create_app
from app.extensions import db
from app.models.geo import Zone
from app.models.iot import Sensor

MQTT_HOST = os.environ.get("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
API = os.environ.get("BACKEND_URL", "http://backend:5000")

SENSOR_TYPES = [
    ("temp", "°C", 0.0, 45.0),
    ("humidity", "%", 5.0, 100.0),
    ("soil_moisture", "%", 2.0, 60.0),
    ("smoke", "ppm", 0.0, 25.0),
]


def ensure_sensors(n_per_zone=1):
    """Create SIMULATED sensors on a spread of zones if missing."""
    app = create_app()
    with app.app_context():
        existing = Sensor.query.count()
        if existing:
            return Sensor.query.all()
        zones = Zone.query.filter(Zone.code.like("M%")).order_by(Zone.code).all()
        # spread across the parcel
        step = max(1, len(zones) // 12)
        picked = zones[::step][:12]
        sensors = []
        for i, z in enumerate(picked):
            stype = SENSOR_TYPES[i % len(SENSOR_TYPES)][0]
            s = Sensor(
                code=f"SIM-{stype.upper()}-{i+1:02d}",
                zone_id=z.id,
                sensor_type=stype,
                lat=z.centroid_lat or 35.2,
                lon=z.centroid_lon or -5.34,
                simulated=True,
            )
            db.session.add(s)
            sensors.append(s)
        db.session.commit()
        print(f"[sim] created {len(sensors)} simulated sensors")
        return sensors


def current_weather_hint():
    """Best-effort real weather anchor from our own API (observed Open-Meteo)."""
    try:
        r = requests.get(f"{API}/api/v1/data/metrics/latest", timeout=5)
        data = r.json()
        out = {}
        for row in data:
            out[row["metric"]] = row["value"]
        return out
    except Exception:
        return {}


def generate(sensor, weather):
    """One plausible reading for a sensor type."""
    hour = datetime.now(timezone.utc).hour
    diurnal = math.sin((hour - 9) / 24 * 2 * math.pi)  # peak ~15h
    jitter = random.uniform(-1, 1)
    st = sensor.sensor_type
    if st == "temp":
        base = weather.get("temp_c", 18.0)
        return round(base + diurnal * 6 + jitter * 1.5, 2), "°C"
    if st == "humidity":
        base = weather.get("humidity_pct", 60.0)
        return round(max(5, min(100, base - diurnal * 25 + jitter * 8)), 2), "%"
    if st == "soil_moisture":
        base = max(2.0, weather.get("humidity_pct", 60.0) * 0.45 - 10)
        return round(max(1.0, min(60.0, base + jitter * 3)), 2), "%"
    if st == "smoke":
        # near-zero baseline, rare spikes
        spike = random.random() < 0.02
        return round(random.uniform(0, 2) + (random.uniform(8, 20) if spike else 0), 2), "ppm"
    return 0.0, None


def publish_once(client, sensors, weather):
    now = datetime.now(timezone.utc).isoformat()
    for s in sensors:
        value, unit = generate(s, weather)
        payload = {
            "sensor_code": s.code,
            "ts": now,
            "metric": s.sensor_type,
            "value": value,
            "unit": unit,
            "simulated": True,
        }
        client.publish(f"forest/{s.zone_id}/reading", json.dumps(payload))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()

    sensors = ensure_sensors()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(MQTT_HOST, MQTT_PORT, 60)
    client.loop_start()

    weather = current_weather_hint()
    print(f"[sim] weather anchor: {weather}")
    while True:
        publish_once(client, sensors, weather)
        if args.once:
            break
        time.sleep(args.interval)
    client.loop_stop()


if __name__ == "__main__":
    main()
