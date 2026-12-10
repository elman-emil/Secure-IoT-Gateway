# EMDT FastAPI Backend: Secure IoT Gateway

The REST API of the Electric Mobility Digital Twin (EMDT).
Maintained by Camelia Zameni (FastAPI part) for the Secure IoT Gateway team.

It receives car data, checks it, stores it and serves it to the dashboard.
In the full system, clients reach this API only through **Kong**, with JWT tokens from **Authentik**.

```
Car (simulated) --MQTT--> broker --> FastAPI --> PostgreSQL / SQLite
Dashboard --HTTP--> Kong (JWT check) --> FastAPI
FastAPI --MQTT--> car (commands)
```

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs** to test every endpoint in the browser.

The defaults work with no extra setup: an SQLite file (`emdt.db`), no login and no MQTT.

Send fake car data from a second terminal:

```powershell
python simulator/simulate_vehicle.py --mode http
```

Run the tests:

```powershell
pytest
```

## Endpoints

| Method | Endpoint | What it does | Status codes |
|---|---|---|---|
| GET | `/health` | Is the API running? | 200 |
| GET | `/vehicles` | List all vehicles | 200 |
| GET | `/vehicles/{vehicle_id}` | Vehicle info + latest data | 200, 404 |
| GET | `/vehicles/{vehicle_id}/battery` | Latest battery state | 200, 404 |
| GET | `/vehicles/{vehicle_id}/telemetry?limit=50` | Data history, newest first | 200, 404 |
| GET | `/vehicles/{vehicle_id}/stats` | Average/max speed, min battery | 200, 404 |
| POST | `/telemetry` | Receive sensor data | 201, 422 |
| POST | `/vehicles/{vehicle_id}/commands` | Send a command (admin/operator only) | 202, 403, 404, 422 |
| GET | `/vehicles/{vehicle_id}/commands` | Command history | 200 |

Example telemetry:

```json
{
  "vehicle_id": "polestar-01",
  "speed_kmh": 82.5,
  "battery_percent": 76,
  "battery_temp_c": 31.0,
  "charging": false,
  "latitude": 60.9827,
  "longitude": 25.6612
}
```

Commands: `set_speed_limit` (needs `value` in km/h), `start_charging`, `stop_charging`, `lock`, `unlock`.

## Security in this backend

| Layer | How |
|---|---|
| Authentication | JWT check with Authentik's public keys (`AUTH_ENABLED=true`), on top of Kong |
| Access control | Only `admin` / `operator` roles can send commands (403 otherwise) |
| Input validation | Pydantic: wrong types, impossible values, unknown fields → 422 |
| Database safety | SQLAlchemy uses parameterized queries (no SQL injection) |
| CORS | Only the frontend addresses in `CORS_ORIGINS` |
| MQTT | Messages are validated; vehicle id must match the topic; TLS option (`MQTT_TLS`) |
| Container | Runs as a normal user, not root |

## For each team member

- **Aliyyu (PostgreSQL):** set `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/emdt`. Tables are created on start (`vehicles`, `telemetry`, `commands`).
- **Waltteri (Kong + Authentik):** create a Kong service pointing to `http://<api-host>:8000`, with routes `/vehicles` and `/telemetry`. Set `AUTH_ENABLED=true`, `JWKS_URL`, `JWT_ISSUER` (and `JWT_AUDIENCE` if used). Roles are read from the `groups` claim.
- **Praful (IoT):** publish JSON to `vehicles/<vehicle_id>/telemetry` and listen on `vehicles/<vehicle_id>/commands`. See `simulator/simulate_vehicle.py --mode mqtt`.
- **Elman (observability):** logs go to stdout (`emdt.mqtt` logger for rejected messages). `/health` can be used for uptime checks.
- **Azure team:** the endpoints and data models here are the reference for the C# Azure Function REST API.

## Full stack with Docker

```powershell
docker compose up --build
python simulator/simulate_vehicle.py --mode mqtt
```

This starts PostgreSQL, a Mosquitto MQTT broker and the API. The broker config is for development only: it has no password and no TLS.

## Project structure

```
app/
  main.py          app, CORS, routers
  config.py        settings from .env
  database.py      database connection
  models.py        tables
  schemas.py       Pydantic validation
  security.py      JWT + roles
  services.py      shared logic
  mqtt_client.py   MQTT listener and command publisher
  routers/         vehicles, telemetry, commands
simulator/         fake Polestar
tests/             pytest tests
```
