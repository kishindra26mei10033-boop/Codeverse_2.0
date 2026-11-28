"""Section Controller and CRM endpoints."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

from anyio import from_thread

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.auth import require_crm_api_key
from backend.app.database import get_db
from backend.app.redis_client import get_redis_client
from backend.app.models.db_models import (
    CRMIncident,
    CRMIncidentType,
    DwellDecision,
    DwellDecisionStatus,
    LiveTrainState,
    Schedule,
    Station,
    Train,
)
from backend.app.websocket_manager import websocket_manager
from backend.app.timeutils import as_utc

router = APIRouter(
    prefix="/api/crm",
    tags=["section-controller-crm"],
    dependencies=[Depends(require_crm_api_key)],
)


class ExtensionApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved_extra_sec: int = Field(ge=0)
    controller_notes: str | None = Field(default=None, max_length=2000)


class IncidentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    train_no: str = Field(min_length=1, max_length=16)
    station_code: str = Field(min_length=1, max_length=16)
    coach_no: str = Field(min_length=1, max_length=16)
    issue_type: CRMIncidentType
    notes: str = Field(default="", max_length=5000)


class StationPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min_safety_dwell_sec: int | None = Field(default=None, ge=1, le=3600)
    unreserved_multiplier: float | None = Field(default=None, gt=0, le=10)


def _as_incident_response(incident: CRMIncident) -> dict:
    return {
        "id": incident.id,
        "train_no": incident.train_no,
        "station_code": incident.station_code,
        "coach_no": incident.coach_no,
        "issue_type": incident.issue_type.value,
        "notes": incident.notes,
        "resolved": incident.resolved,
        "created_at": incident.created_at.isoformat() if incident.created_at else None,
    }


@router.get("/pending-approvals")
def get_pending_approvals(db: Session = Depends(get_db)) -> list[dict]:
    decisions = db.scalars(
        select(DwellDecision)
        .where(DwellDecision.status == DwellDecisionStatus.PENDING_CONTROLLER)
        .order_by(DwellDecision.created_at.asc())
    ).all()
    return [
        {
            "id": item.id,
            "train_no": item.train_no,
            "station_code": item.station_code,
            "bottleneck_coach": item.bottleneck_coach,
            "recommended_dwell_sec": item.recommended_dwell_sec,
            "requested_extra_sec": item.requested_extra_sec,
            "actual_target_departure": item.actual_target_departure.isoformat(),
            "status": item.status.value,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in decisions
    ]


@router.post("/approve-extension/{decision_id}")
def approve_extension(
    decision_id: int,
    request: ExtensionApprovalRequest,
    db: Session = Depends(get_db),
    cache: Redis = Depends(get_redis_client),
) -> dict:
    decision = db.get(DwellDecision, decision_id)
    if decision is None:
        raise HTTPException(status_code=404, detail="Dwell decision was not found")
    if decision.status != DwellDecisionStatus.PENDING_CONTROLLER:
        raise HTTPException(status_code=409, detail="Decision is not pending controller approval")
    if request.approved_extra_sec > decision.requested_extra_sec:
        raise HTTPException(
            status_code=422,
            detail="approved_extra_sec cannot exceed the requested extension",
        )

    schedule = db.get(Schedule, decision.schedule_id) if decision.schedule_id else None
    if schedule is None:
        schedule = db.scalar(
            select(Schedule)
            .where(
                Schedule.train_no == decision.train_no,
                Schedule.station_code == decision.station_code,
            )
            .order_by(Schedule.scheduled_arrival.desc())
            .limit(1)
        )
    station = db.get(Station, decision.station_code)
    train = db.get(Train, decision.train_no)
    live = db.get(LiveTrainState, decision.train_no)
    if schedule is None or station is None or train is None or live is None:
        raise HTTPException(status_code=409, detail="Required schedule, station, train, or live telemetry is missing")

    # The controller may approve the full requested extension or cap it.
    # The station's hard floor is never bypassed.
    approved_dwell_sec = max(
        station.min_safety_dwell_sec,
        schedule.static_dwell_sec + request.approved_extra_sec,
    )
    new_target_departure = max(
        as_utc(schedule.scheduled_departure),
        (as_utc(decision.arrival_reference) if decision.arrival_reference else as_utc(live.predicted_arrival)) + timedelta(seconds=approved_dwell_sec),
    )

    redis_key = f"public:train:{decision.train_no}:status"
    try:
        raw_snapshot = cache.get(redis_key)
    except RedisError as exc:
        raise HTTPException(status_code=503, detail="Public Redis cache is unavailable") from exc
    if raw_snapshot is None:
        raise HTTPException(status_code=503, detail="Cannot update approval: public Redis snapshot is missing")
    try:
        snapshot = json.loads(raw_snapshot)
        required = {
            "public_doors_closing_at",
            "crowd_level",
            "coach_composition",
            "platform_no",
            "predicted_arrival",
        }
        if set(snapshot) != required:
            raise ValueError("unexpected public snapshot shape")
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Public Redis snapshot is invalid") from exc

    snapshot["public_doors_closing_at"] = (new_target_departure - timedelta(seconds=60)).isoformat()
    snapshot["predicted_arrival"] = as_utc(live.predicted_arrival).isoformat()

    decision.recommended_dwell_sec = approved_dwell_sec
    decision.actual_target_departure = new_target_departure
    decision.status = DwellDecisionStatus.APPROVED_BY_CONTROLLER
    decision.controller_approved_extra_sec = request.approved_extra_sec
    decision.controller_notes = request.controller_notes
    decision.controller_approved_at = datetime.now(timezone.utc)

    try:
        db.commit()
        cache.set(
            redis_key,
            json.dumps(snapshot, separators=(",", ":")),
            ex=int(os.getenv("PUBLIC_CACHE_TTL_SEC", "1800")),
        )
    except Exception as exc:
        db.rollback()
        # If DB commit succeeded but Redis write failed, this endpoint reports
        # failure so the controller can reconcile the stale public snapshot.
        # A production deployment should add a transactional outbox/worker.
        raise HTTPException(status_code=503, detail="Approval persistence/cache update needs reconciliation") from exc

    operational_payload = {
        "recommended_dwell_sec": decision.recommended_dwell_sec,
        "actual_target_departure": decision.actual_target_departure.isoformat(),
        "bottleneck_coach": decision.bottleneck_coach,
        "requires_controller_approval": False,
        "requested_extra_sec": decision.requested_extra_sec,
        "controller_approved_extra_sec": request.approved_extra_sec,
        "controller_notes": request.controller_notes,
        "offline_cached_at": datetime.now(timezone.utc).isoformat(),
    }
    event = {
        "event": "controller_extension_resolved",
        "decision_id": decision.id,
        "train_no": decision.train_no,
        "station_code": decision.station_code,
        "status": decision.status.value,
        "operational_payload": operational_payload,
    }
    from_thread.run(websocket_manager.broadcast_ops_and_cab, decision.station_code, decision.train_no, event)

    return {
        "decision_id": decision.id,
        "status": decision.status.value,
        "operational_payload": operational_payload,
        "public_snapshot_updated": True,
    }


@router.post("/incidents", status_code=status.HTTP_201_CREATED)
def create_incident(
    request: IncidentCreateRequest,
    db: Session = Depends(get_db),
) -> dict:
    incident = CRMIncident(
        train_no=request.train_no,
        station_code=request.station_code,
        coach_no=request.coach_no,
        issue_type=request.issue_type,
        notes=request.notes,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return _as_incident_response(incident)


@router.get("/incidents")
def get_incidents(
    train_no: str | None = Query(default=None),
    station_code: str | None = Query(default=None),
    resolved: bool | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(CRMIncident).order_by(CRMIncident.created_at.desc()).limit(limit)
    if train_no:
        statement = statement.where(CRMIncident.train_no == train_no)
    if station_code:
        statement = statement.where(CRMIncident.station_code == station_code)
    if resolved is not None:
        statement = statement.where(CRMIncident.resolved == resolved)
    incidents = db.scalars(statement).all()
    return [_as_incident_response(item) for item in incidents]


@router.patch("/stations/{station_code}")
def patch_station(
    station_code: str,
    request: StationPatchRequest,
    db: Session = Depends(get_db),
) -> dict:
    station = db.get(Station, station_code)
    if station is None:
        raise HTTPException(status_code=404, detail="Station was not found")
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one station setting must be supplied")
    for field, value in changes.items():
        if value is not None:
            setattr(station, field, value)
    db.commit()
    db.refresh(station)
    return {
        "station_code": station.station_code,
        "name": station.name,
        "min_safety_dwell_sec": station.min_safety_dwell_sec,
        "unreserved_multiplier": station.unreserved_multiplier,
        "platform_count": station.platform_count,
    }
