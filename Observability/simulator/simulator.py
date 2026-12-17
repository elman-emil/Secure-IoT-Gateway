"""Telemetry simulator that writes to a local InfluxDB (learning sandbox).

Follows contracts/telemetry-schema.json. Configure with environment variables.
Run:  pip install -r requirements.txt
      python simulator.py
"""
import os
import random
import time
from datetime import datetime, timezone

from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

URL = os.getenv("INFLUX_URL", "http://localhost:8086")
TOKEN = os.environ["INFLUX_TOKEN"]  # required, never hardcode
ORG = os.getenv("INFLUX_ORG", "emdt")
BUCKET = os.getenv("INFLUX_BUCKET", "telemetry")
VEHICLE_ID = os.getenv("VEHICLE_ID", "veh1")

client = InfluxDBClient(url=URL, token=TOKEN, org=ORG)
write_api = client.write_api(write_options=SYNCHRONOUS)

soc, temp, speed = 80.0, 24.0, 0.0
print("Sending telemetry. Press Ctrl+C to stop.")
try:
    while True:
        soc = max(0.0, soc - random.uniform(0.0, 0.1))
        temp += random.uniform(-0.3, 0.4)
        speed = max(0.0, min(130.0, speed + random.uniform(-5, 5)))
        point = (
            Point("battery")
            .tag("vehicle_id", VEHICLE_ID)
            .field("soc_percent", round(soc, 2))
            .field("battery_temp_c", round(temp, 2))
            .field("speed_kmh", round(speed, 1))
            .time(datetime.now(timezone.utc))
        )
        write_api.write(bucket=BUCKET, record=point)
        print(f"sent soc={soc:.1f} temp={temp:.1f} speed={speed:.0f}")
        time.sleep(1)
except KeyboardInterrupt:
    print("Stopped.")
finally:
    client.close()
