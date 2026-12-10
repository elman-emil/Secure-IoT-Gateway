"""API tests. Run with:  pytest"""
import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app

GOOD = {"vehicle_id": "polestar-01", "speed_kmh": 82.5, "battery_percent": 76,
        "battery_temp_c": 31.0, "timestamp": "2026-12-01T10:15:00Z"}


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as c:  # runs startup: creates tables
        yield c
    Base.metadata.drop_all(bind=engine)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_post_good_telemetry(client):
    r = client.post("/telemetry", json=GOOD)
    assert r.status_code == 201
    assert r.json()["battery_percent"] == 76


def test_bad_telemetry_rejected(client):
    bad = {"vehicle_id": "polestar-01", "speed_kmh": "fast", "battery_percent": 140}
    r = client.post("/telemetry", json=bad)
    assert r.status_code == 422
    fields = {e["loc"][-1] for e in r.json()["detail"]}
    assert {"speed_kmh", "battery_percent"} <= fields


def test_unknown_field_rejected(client):
    r = client.post("/telemetry", json={**GOOD, "hack": "DROP TABLE"})
    assert r.status_code == 422


def test_bad_vehicle_id_rejected(client):
    r = client.post("/telemetry", json={**GOOD, "vehicle_id": "x'; DROP TABLE vehicles;--"})
    assert r.status_code == 422


def test_get_vehicle_and_battery(client):
    client.post("/telemetry", json=GOOD)
    v = client.get("/vehicles/polestar-01")
    assert v.status_code == 200
    assert v.json()["latest"]["speed_kmh"] == 82.5
    b = client.get("/vehicles/polestar-01/battery")
    assert b.status_code == 200
    assert b.json()["battery_percent"] == 76


def test_unknown_vehicle_404(client):
    assert client.get("/vehicles/nope").status_code == 404


def test_history_and_stats(client):
    client.post("/telemetry", json=GOOD)
    client.post("/telemetry", json={**GOOD, "speed_kmh": 40, "timestamp": "2026-12-01T10:16:00Z"})
    h = client.get("/vehicles/polestar-01/telemetry?limit=10").json()
    assert len(h) == 2 and h[0]["speed_kmh"] == 40  # newest first
    s = client.get("/vehicles/polestar-01/stats").json()
    assert s["readings"] == 2 and s["max_speed_kmh"] == 82.5


def test_send_command(client):
    client.post("/telemetry", json=GOOD)
    r = client.post("/vehicles/polestar-01/commands", json={"command": "set_speed_limit", "value": 100})
    assert r.status_code == 202
    assert r.json()["status"] == "queued"  # MQTT is off in tests
    assert len(client.get("/vehicles/polestar-01/commands").json()) == 1


def test_command_validation(client):
    client.post("/telemetry", json=GOOD)
    assert client.post("/vehicles/polestar-01/commands", json={"command": "set_speed_limit"}).status_code == 422
    assert client.post("/vehicles/polestar-01/commands", json={"command": "self_destruct"}).status_code == 422


def test_command_unknown_vehicle(client):
    r = client.post("/vehicles/ghost/commands", json={"command": "lock"})
    assert r.status_code == 404
