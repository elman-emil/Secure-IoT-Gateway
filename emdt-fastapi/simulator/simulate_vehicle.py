"""Simulated Polestar: sends realistic telemetry every few seconds.

HTTP mode (no broker needed):
    python simulator/simulate_vehicle.py --mode http
MQTT mode (needs a broker, e.g. docker compose up):
    python simulator/simulate_vehicle.py --mode mqtt
"""
import argparse
import json
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


class Car:
    def __init__(self, vehicle_id: str):
        self.vehicle_id = vehicle_id
        self.speed = 0.0
        self.battery = 90.0
        self.temp = 25.0
        self.lat, self.lon = 60.9827, 25.6612  # Lahti
        self.charging = False

    def step(self) -> dict:
        if self.battery < 15:
            self.charging = True
        elif self.battery > 95:
            self.charging = False

        if self.charging:
            self.speed = 0.0
            self.battery = min(100.0, self.battery + 2.0)
        else:
            self.speed = max(0.0, min(130.0, self.speed + random.uniform(-10, 12)))
            self.battery = max(0.0, self.battery - self.speed / 400)
            self.lat += random.uniform(-0.001, 0.001)
            self.lon += random.uniform(-0.001, 0.001)
        self.temp = max(15.0, min(45.0, self.temp + random.uniform(-0.5, 0.6)))

        return {
            "vehicle_id": self.vehicle_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "speed_kmh": round(self.speed, 1),
            "battery_percent": round(self.battery, 1),
            "battery_temp_c": round(self.temp, 1),
            "charging": self.charging,
            "latitude": round(self.lat, 6),
            "longitude": round(self.lon, 6),
        }


def send_http(url: str, data: dict, token: str | None) -> None:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{url}/telemetry", json.dumps(data).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            print(resp.status, data)
    except urllib.error.HTTPError as e:
        print("Error", e.code, e.read().decode())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["http", "mqtt"], default="http")
    p.add_argument("--vehicle", default="polestar-01")
    p.add_argument("--url", default="http://127.0.0.1:8000", help="API (or Kong) address")
    p.add_argument("--token", default=None, help="JWT, when AUTH_ENABLED=true")
    p.add_argument("--host", default="localhost", help="MQTT broker")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--interval", type=float, default=2.0)
    args = p.parse_args()

    car = Car(args.vehicle)
    client = None
    if args.mode == "mqtt":
        import paho.mqtt.client as mqtt

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{args.vehicle}")
        client.on_message = lambda c, u, m: print("COMMAND received:", m.payload.decode())
        client.connect(args.host, args.port)
        client.subscribe(f"vehicles/{args.vehicle}/commands", qos=1)
        client.loop_start()

    print(f"Simulating {args.vehicle} ({args.mode}). Ctrl+C to stop.")
    try:
        while True:
            data = car.step()
            if client:
                client.publish(f"vehicles/{args.vehicle}/telemetry", json.dumps(data), qos=1)
                print("MQTT", data)
            else:
                send_http(args.url, data, args.token)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        if client:
            client.loop_stop()
            client.disconnect()


if __name__ == "__main__":
    main()
