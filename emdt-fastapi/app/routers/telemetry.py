"""Receive sensor data over HTTP (main path in the full system is MQTT)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import TelemetryIn, TelemetryOut
from app.security import User, get_current_user
from app.services import save_telemetry

router = APIRouter(tags=["telemetry"])


@router.post(
    "/telemetry",
    response_model=TelemetryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Send sensor data",
)
def post_telemetry(
    data: TelemetryIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Bad data (wrong types, impossible values, unknown fields) is rejected with 422."""
    return save_telemetry(db, data)
