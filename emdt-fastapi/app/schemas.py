"""Pydantic models: they describe and validate the data going in and out of the API."""
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VehicleId = Field(pattern=r"^[A-Za-z0-9_-]{1,50}$", examples=["polestar-01"])


class TelemetryIn(BaseModel):
    """Sensor data sent by the car (over MQTT or POST /telemetry)."""

    model_config = ConfigDict(extra="forbid")  # unknown fields are rejected

    vehicle_id: str = VehicleId
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    speed_kmh: float = Field(ge=0, le=300, examples=[82.5])
    battery_percent: float = Field(ge=0, le=100, examples=[76])
    battery_temp_c: float | None = Field(default=None, ge=-40, le=100, examples=[31.0])
    charging: bool = False
    latitude: float | None = Field(default=None, ge=-90, le=90, examples=[60.9827])
    longitude: float | None = Field(default=None, ge=-180, le=180, examples=[25.6612])


class TelemetryOut(TelemetryIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    received_at: datetime


class BatteryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vehicle_id: str
    battery_percent: float
    battery_temp_c: float | None
    charging: bool
    timestamp: datetime


class VehicleOut(BaseModel):
    vehicle_id: str
    model: str
    created_at: datetime
    last_seen: datetime | None = None
    latest: TelemetryOut | None = None


CommandName = Literal["set_speed_limit", "start_charging", "stop_charging", "lock", "unlock"]


class CommandIn(BaseModel):
    """A command for the car. set_speed_limit needs a value (km/h)."""

    model_config = ConfigDict(extra="forbid")

    command: CommandName
    value: float | None = Field(default=None, ge=0, le=250, examples=[100])

    @model_validator(mode="after")
    def check_value(self):
        if self.command == "set_speed_limit" and self.value is None:
            raise ValueError("set_speed_limit needs a value in km/h")
        if self.command != "set_speed_limit" and self.value is not None:
            raise ValueError(f"{self.command} does not take a value")
        return self


class CommandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: str
    command: str
    value: float | None
    status: str
    issued_by: str
    created_at: datetime
