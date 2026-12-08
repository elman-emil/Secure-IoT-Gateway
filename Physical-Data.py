import json
import time
import random
from datetime import datetime
import csv
import os

import paho.mqtt.client as mqtt

# --------------------------------------------------
# MQTT SETTINGS
# --------------------------------------------------

MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883

client = mqtt.Client()
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# --------------------------------------------------
# CSV EXPORT SETTINGS
# --------------------------------------------------
CSV_FILENAME = "ev_telemetry.csv"

# Check if file exists to write headers only once
file_exists = os.path.exists(CSV_FILENAME)

csv_file = open(CSV_FILENAME, mode="a", newline="", encoding="utf-8")
csv_writer = csv.writer(csv_file)

# Write header if the file is newly created
if not file_exists:
    csv_writer.writerow([
        "timestamp", "vehicle_id", "vehicle_state", "vehicle_status",
        "speed_kmh", "soc_percent", "latitude", "longitude",
        "voltage_v", "current_a", "battery_temp_c", "estimated_range_km"
    ])

# --------------------------------------------------
# CREATE 15 SIMULATED VEHICLES
# --------------------------------------------------

vehicles = {}
for i in range(1, 16):
    vehicle_id = f"EV{i:03d}"
    vehicles[vehicle_id] = {
        "soc": random.uniform(60, 100),
        "voltage": random.uniform(350, 420),
        "current": random.uniform(5, 40),
        "battery_temp": random.uniform(25, 35),
        "speed": random.randint(0, 90),
        "previous_speed": 0,
        "odometer": random.randint(1000, 50000),
        "latitude": 60.9827,
        "longitude": 25.6615,
        "charging": False,
        "battery_health": random.randint(90, 100),
        "state": random.choice(["parked", "driving"])
    }

# --------------------------------------------------
# MAIN LOOP
# --------------------------------------------------

try:
    while True:
        for vehicle_id, vehicle in vehicles.items():
            # ==========================================
            # VEHICLE STATE MACHINE
            # ==========================================
            vehicle["previous_speed"] = vehicle["speed"]

            if vehicle["soc"] <= 20:
                vehicle["state"] = "charging"

            if vehicle["state"] == "driving":
                vehicle["speed"] = random.randint(20, 120)
                if random.random() < 0.05:
                    vehicle["state"] = "parked"
            elif vehicle["state"] == "parked":
                vehicle["speed"] = 0
                if random.random() < 0.10:
                    vehicle["state"] = "driving"
            elif vehicle["state"] == "charging":
                vehicle["speed"] = 0

            # Odometer & GPS
            vehicle["odometer"] += vehicle["speed"] * 0.001
            if vehicle["state"] == "driving":
                vehicle["latitude"] += random.uniform(-0.0002, 0.0002)
                vehicle["longitude"] += random.uniform(-0.0002, 0.0002)

            # Battery & Regenerative Braking
            if vehicle["state"] == "driving":
                vehicle["soc"] -= vehicle["speed"] * 0.002
            elif vehicle["state"] == "parked":
                vehicle["soc"] -= 0.01

            if vehicle["speed"] < vehicle["previous_speed"]:
                vehicle["soc"] += random.uniform(0.01, 0.03)

            if vehicle["state"] == "charging":
                vehicle["charging"] = True
                if vehicle["soc"] < 80:
                    vehicle["soc"] += 1.2
                else:
                    vehicle["soc"] += 0.4
                if vehicle["soc"] >= 95:
                    vehicle["soc"] = 95
                    vehicle["charging"] = False
                    vehicle["state"] = "parked"
            else:
                vehicle["charging"] = False

            vehicle["soc"] = max(0, min(100, vehicle["soc"]))
            vehicle["voltage"] = round(350 + (vehicle["soc"] / 100) * 70, 2)

            if vehicle["charging"]:
                vehicle["current"] = round(random.uniform(30, 60), 2)
            elif vehicle["state"] == "driving":
                vehicle["current"] = round(random.uniform(15, 45), 2)
            else:
                vehicle["current"] = round(random.uniform(1, 10), 2)

            if vehicle["state"] == "driving":
                vehicle["battery_temp"] += random.uniform(0, 0.5)
            elif vehicle["state"] == "charging":
                vehicle["battery_temp"] += random.uniform(0, 0.3)
            else:
                vehicle["battery_temp"] += random.uniform(-0.2, 0.2)
            
            vehicle["battery_temp"] = round(max(20, min(55, vehicle["battery_temp"])), 2)

            # Status & Metrics
            estimated_range = round((vehicle["soc"] * 4) * (vehicle["battery_health"] / 100), 0)

            if vehicle["soc"] < 10:
                vehicle_status = "Needs Charging"
            elif vehicle["battery_temp"] > 45:
                vehicle_status = "Temperature Warning"
            elif vehicle["charging"]:
                vehicle_status = "Charging"
            elif vehicle["state"] == "parked":
                vehicle_status = "Parked"
            else:
                vehicle_status = "Operational"

            timestamp_str = datetime.now().isoformat()

            # ==========================================
            # PAYLOAD & MQTT PUBLISH
            # ==========================================
            payload = {
                "vehicle_id": vehicle_id,
                "timestamp": timestamp_str,
                "vehicle_state": vehicle["state"],
                "vehicle_status": vehicle_status,
                "speed_kmh": vehicle["speed"],
                "soc_percent": round(vehicle["soc"], 2),
                "estimated_range_km": estimated_range,
                "voltage_v": vehicle["voltage"],
                "current_a": vehicle["current"],
                "battery_temp_c": vehicle["battery_temp"],
                "charging": vehicle["charging"],
                "latitude": round(vehicle["latitude"], 6),
                "longitude": round(vehicle["longitude"], 6)
            }

            topic = f"vehicle/{vehicle_id}/telemetry"
            client.publish(topic, json.dumps(payload))

            # ==========================================
            # WRITE TO CSV FILE
            # ==========================================
            csv_writer.writerow([
                timestamp_str,
                vehicle_id,
                vehicle["state"],
                vehicle_status,
                vehicle["speed"],
                round(vehicle["soc"], 2),
                round(vehicle["latitude"], 6),
                round(vehicle["longitude"], 6),
                vehicle["voltage"],
                vehicle["current"],
                vehicle["battery_temp"],
                estimated_range
            ])
            # Flush to ensure data is written immediately to disk
            csv_file.flush()

            print(
                f"[{vehicle_id}] "
                f"State={vehicle['state']} | "
                f"Speed={vehicle['speed']} km/h | "
                f"SOC={round(vehicle['soc'],2)}% | "
                f"Lat/Lon=({round(vehicle['latitude'], 4)}, {round(vehicle['longitude'], 4)})"
            )

        print("-" * 100)
        time.sleep(2)

except KeyboardInterrupt:
    csv_file.close()
    client.disconnect()
    print("\nSimulator stopped and CSV file safely closed.")