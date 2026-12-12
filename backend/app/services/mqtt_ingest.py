"""MQTT subscriber — persists sensor readings published by the simulator.

Run inside backend container: python -m app.services.mqtt_ingest
(or started as a thread when MQTT_INGEST_ENABLED=1).
"""

import json
import os
import time

from app import create_app
from app.extensions import db
from app.models.iot import Sensor, SensorReading

MQTT_HOST = os.environ.get("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
TOPIC = "forest/+/reading"


def handle_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
    except Exception:
        return
    app = userdata["app"]
    with app.app_context():
        sensor = Sensor.query.filter_by(code=payload.get("sensor_code")).first()
        if sensor is None:
            return
        db.session.add(
            SensorReading(
                sensor_id=sensor.id,
                ts=payload.get("ts"),
                metric=payload.get("metric"),
                value=float(payload.get("value")),
                unit=payload.get("unit"),
                nature="simulated",
            )
        )
        db.session.commit()


def main():
    import paho.mqtt.client as mqtt

    app = create_app()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.user_data_set({"app": app})
    client.on_message = handle_message
    client.connect(MQTT_HOST, MQTT_PORT, 60)
    client.subscribe(TOPIC)
    print(f"[mqtt-ingest] subscribed to {TOPIC} on {MQTT_HOST}:{MQTT_PORT}")
    client.loop_forever()


if __name__ == "__main__":
    main()
