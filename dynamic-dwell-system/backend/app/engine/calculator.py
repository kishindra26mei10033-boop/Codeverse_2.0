"""Safety-bounded dynamic dwell calculation and dual payload generation."""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from .bottleneck import (
    LOW_CROWD_PASSENGER_THRESHOLD,
    MODERATE_CROWD_PASSENGER_THRESHOLD,
    CoachLoad,
    CoachAssessment,
    find_bottleneck_coach,
)


class DwellEngineInput(BaseModel):
    """Validated input model; fields map directly to operational data."""

    model_config = ConfigDict(extra="forbid")

    train_no: str = Field(min_length=1)
    station_code: str = Field(min_length=1)
    scheduled_arrival: datetime
    scheduled_departure: datetime
    static_dwell_sec: int = Field(ge=0)
    predicted_arrival: datetime
    current_delay_sec: int
    station_min_safety_floor_sec: int = Field(default=120, ge=1)
    unreserved_crowd_multiplier: float = Field(default=1.0, gt=0)
    max_auto_extension_sec: int = Field(default=120, ge=0)
    coach_loads: list[CoachLoad] = Field(min_length=1)


class CrowdStatus(str, Enum):
    NORMAL = "NORMAL"
    MODERATE = "MODERATE"
    HIGH_CROWD_REACH_EARLY = "HIGH_CROWD_REACH_EARLY"


class OperationalPayload(BaseModel):
    """Operationally relevant output for station and train staff."""

    model_config = ConfigDict(extra="forbid")

    recommended_dwell_sec: int
    actual_target_departure: datetime
    bottleneck_coach: str
    requires_controller_approval: bool
    requested_extra_sec: int


class PublicAppPayload(BaseModel):
    """Conservative passenger-facing output; does not expose extension data."""

    model_config = ConfigDict(extra="forbid")

    public_doors_closing_at: datetime
    crowd_status: CrowdStatus


class DwellEngineResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operational_payload: OperationalPayload
    public_app_payload: PublicAppPayload


def _validate_timestamps(data: DwellEngineInput) -> None:
    """Reject incomparable naive/aware datetime combinations."""

    timestamps = (
        data.scheduled_arrival,
        data.scheduled_departure,
        data.predicted_arrival,
    )
    awareness = {value.utcoffset() is not None for value in timestamps}
    if len(awareness) != 1:
        raise ValueError(
            "scheduled_arrival, scheduled_departure, and predicted_arrival "
            "must all be timezone-aware or all be timezone-naive"
        )
    if data.scheduled_departure < data.scheduled_arrival:
        raise ValueError("scheduled_departure cannot be before scheduled_arrival")


def _crowd_status(bottleneck: CoachAssessment) -> CrowdStatus:
    """Classify demand at the bottleneck coach only (never train-wide sum)."""

    count = bottleneck.passenger_exchange_count
    if count <= LOW_CROWD_PASSENGER_THRESHOLD:
        return CrowdStatus.NORMAL
    if count <= MODERATE_CROWD_PASSENGER_THRESHOLD:
        return CrowdStatus.MODERATE
