"""Read endpoints for the dashboard."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TelemetryRecord, Vehicle
from app.schemas import BatteryOut, TelemetryOut, VehicleOut
from app.security import User, get_current_user
from app.services import latest_telemetry

router = APIRouter(prefix="/vehicles", tags=["vehicles"])

VehicleIdPath = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,50}$", examples=["polestar-01"])]


def _get_vehicle_or_404(db: Session, vehicle_id: str) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=404, detail=f"Vehicle '{vehicle_id}' not found")
    return vehicle


def _vehicle_out(db: Session, vehicle: Vehicle) -> VehicleOut:
    latest = latest_telemetry(db, vehicle.vehicle_id)
    return VehicleOut(
        vehicle_id=vehicle.vehicle_id,
        model=vehicle.model,
        created_at=vehicle.created_at,
        last_seen=latest.timestamp if latest else None,
        latest=TelemetryOut.model_validate(latest) if latest else None,
    )


@router.get("", response_model=list[VehicleOut], summary="List all vehicles")
def list_vehicles(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    vehicles = db.scalars(select(Vehicle).order_by(Vehicle.vehicle_id)).all()
    return [_vehicle_out(db, v) for v in vehicles]


@router.get("/{vehicle_id}", response_model=VehicleOut, summary="Get vehicle information")
def get_vehicle(
    vehicle_id: VehicleIdPath,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _vehicle_out(db, _get_vehicle_or_404(db, vehicle_id))


@router.get("/{vehicle_id}/battery", response_model=BatteryOut, summary="Get latest battery state")
def get_battery(
    vehicle_id: VehicleIdPath,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _get_vehicle_or_404(db, vehicle_id)
    latest = latest_telemetry(db, vehicle_id)
    if latest is None:
        raise HTTPException(status_code=404, detail="No battery data yet")
    return latest


@router.get("/{vehicle_id}/telemetry", response_model=list[TelemetryOut], summary="Telemetry history")
def get_telemetry_history(
    vehicle_id: VehicleIdPath,
    limit: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _get_vehicle_or_404(db, vehicle_id)
    stmt = (
        select(TelemetryRecord)
        .where(TelemetryRecord.vehicle_id == vehicle_id)
        .order_by(TelemetryRecord.timestamp.desc(), TelemetryRecord.id.desc())
        .limit(limit)
    )
    return db.scalars(stmt).all()


@router.get("/{vehicle_id}/stats", summary="Simple statistics for the dashboard")
def get_stats(
    vehicle_id: VehicleIdPath,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _get_vehicle_or_404(db, vehicle_id)
    row = db.execute(
        select(
            func.count(TelemetryRecord.id),
            func.avg(TelemetryRecord.speed_kmh),
            func.max(TelemetryRecord.speed_kmh),
            func.min(TelemetryRecord.battery_percent),
        ).where(TelemetryRecord.vehicle_id == vehicle_id)
    ).one()
    return {
        "vehicle_id": vehicle_id,
        "readings": row[0],
        "avg_speed_kmh": round(row[1], 1) if row[1] is not None else None,
        "max_speed_kmh": row[2],
        "min_battery_percent": row[3],
    }
