# EV / BMS Simulator 🚗⚡

A Python simulation that models **15 Electric Vehicles (EVs)**, tracks their Battery Management System (BMS) data, broadcasts live telemetry over MQTT, and logs all records to a CSV file.

---

## ✨ What It Simulates
- **15 Independent EVs:** Each vehicle manages its own state (`driving`, `parked`, or `charging`).
- **Battery Management (BMS):** Tracks State of Charge (SOC), voltage, current, battery health, and temperature.
- **Live Telemetry:** Monitors vehicle speed, odometer, and estimated driving range.
- **GPS Movement:** Updates latitude and longitude coordinates while driving.
- **Smart Charging & Regen:** Handles charging curves, temperature alerts, and regenerative braking.
- **Dual Output:** Publishes live JSON payloads to MQTT (`vehicle/EV###/telemetry`) and saves logs to `ev_telemetry.csv`.

---

## 🛠️ Prerequisites
Before running the simulator, make sure you have:
1. **Python 3.6+** installed on your computer.
2. **Internet access** (to connect to the public HiveMQ broker).
3. The **`paho-mqtt`** Python library.

Install the required library via terminal or command prompt:
```bash
pip install paho-mqtt