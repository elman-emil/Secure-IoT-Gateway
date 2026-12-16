from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine, func, select
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).parent

# ---------- Database (swap the URL for Postgres/MySQL if you like) ----------
engine = create_engine("sqlite:///./ev_telemetry.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Telemetry(Base):
    """One row per vehicle per update, same columns as ev_telemetry.csv."""
    __tablename__ = "telemetry"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, index=True)  # stored as naive UTC
    vehicle_id = Column(String, index=True)
    vehicle_state = Column(String)
    vehicle_status = Column(String)
    speed_kmh = Column(Float)
    soc_percent = Column(Float)
    latitude = Column(Float)
    longitude = Column(Float)
    voltage_v = Column(Float)
    current_a = Column(Float)
    battery_temp_c = Column(Float)
    estimated_range_km = Column(Float)

    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        d["timestamp"] = self.timestamp.isoformat() + "Z"  # UTC, so browsers show local time
        return d


Base.metadata.create_all(engine)


# ---------- Request schema (FastAPI validates every row) ----------
class TelemetryIn(BaseModel):
    timestamp: datetime | None = None  # optional: server time is used if missing
    vehicle_id: str
    vehicle_state: str
    vehicle_status: str
    speed_kmh: float
    soc_percent: float
    latitude: float
    longitude: float
    voltage_v: float
    current_a: float
    battery_temp_c: float
    estimated_range_km: float


# ---------- WebSocket hub ----------
class Hub:
    def __init__(self):
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket):
        self.clients.discard(ws)

    async def broadcast(self, payload):
        for ws in list(self.clients):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(ws)


hub = Hub()
app = FastAPI()


# ---------- Routes ----------
@app.post("/data")
async def receive_data(items: list[TelemetryIn]):
    """Accepts a batch of rows, saves them, and pushes them to every open browser."""
    rows = []
    for item in items:
        ts = item.timestamp or datetime.now(timezone.utc)
        # The simulator writes local time without a timezone. astimezone() treats a
        # naive time as this machine's local time and converts it to UTC.
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
        rows.append(Telemetry(timestamp=ts, **item.model_dump(exclude={"timestamp"})))

    with SessionLocal() as db:
        db.add_all(rows)
        db.commit()
        saved = [r.to_dict() for r in rows]

    await hub.broadcast(saved)
    return {"inserted": len(saved)}


@app.get("/latest")
def latest():
    """Newest row for each vehicle (used to fill the fleet table on page load)."""
    newest_ids = select(func.max(Telemetry.id)).group_by(Telemetry.vehicle_id)
    with SessionLocal() as db:
        rows = (
            db.query(Telemetry)
            .filter(Telemetry.id.in_(newest_ids))
            .order_by(Telemetry.vehicle_id)
            .all()
        )
    return [r.to_dict() for r in rows]


@app.get("/history")
def history(vehicle_id: str | None = None, limit: int = 300):
    """Most recent rows (optionally for one vehicle), oldest first, for the timeline chart."""
    with SessionLocal() as db:
        q = db.query(Telemetry)
        if vehicle_id:
            q = q.filter(Telemetry.vehicle_id == vehicle_id)
        rows = q.order_by(Telemetry.id.desc()).limit(limit).all()
    return [r.to_dict() for r in reversed(rows)]


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await hub.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keeps the connection open
    except WebSocketDisconnect:
        hub.disconnect(ws)


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html") 