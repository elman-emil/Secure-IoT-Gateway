"""Shared logic used by the REST endpoints and the MQTT listener."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import TelemetryRecord, Vehicle
from app.schemas import TelemetryIn


def save_telemetry(db: Session, data: TelemetryIn) -> TelemetryRecord:
    """Store one telemetry reading. A new vehicle is registered automatically."""
    if db.get(Vehicle, data.vehicle_id) is None:
        db.add(Vehicle(vehicle_id=data.vehicle_id))
        db.flush()

    record = TelemetryRecord(**data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def latest_telemetry(db: Session, vehicle_id: str) -> TelemetryRecord | None:
    stmt = (
        select(TelemetryRecord)
        .where(TelemetryRecord.vehicle_id == vehicle_id)
        .order_by(TelemetryRecord.timestamp.desc(), TelemetryRecord.id.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()
