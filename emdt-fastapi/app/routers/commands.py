"""Send commands to the car (sensitive: admin/operator only)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import mqtt_client
from app.database import get_db
from app.models import Command, Vehicle
from app.schemas import CommandIn, CommandOut
from app.security import User, get_current_user, require_command_role

router = APIRouter(prefix="/vehicles", tags=["commands"])

VehicleIdPath = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,50}$", examples=["polestar-01"])]


@router.post(
    "/{vehicle_id}/commands",
    response_model=CommandOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send a command to the vehicle",
)
def send_command(
    body: CommandIn,
    vehicle_id: VehicleIdPath,
    db: Session = Depends(get_db),
    user: User = Depends(require_command_role),
):
    if db.get(Vehicle, vehicle_id) is None:
        raise HTTPException(status_code=404, detail=f"Vehicle '{vehicle_id}' not found")

    cmd = Command(vehicle_id=vehicle_id, command=body.command, value=body.value,
                  issued_by=user.username)
    db.add(cmd)
    db.commit()
    db.refresh(cmd)

    # Forward to the car over MQTT when MQTT is enabled
    if mqtt_client.publish_command(vehicle_id, {"id": cmd.id, "command": cmd.command, "value": cmd.value}):
        cmd.status = "sent"
        db.commit()
    return cmd


@router.get("/{vehicle_id}/commands", response_model=list[CommandOut], summary="Command history")
def list_commands(
    vehicle_id: VehicleIdPath,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Command).where(Command.vehicle_id == vehicle_id).order_by(Command.id.desc())
    return db.scalars(stmt).all()
