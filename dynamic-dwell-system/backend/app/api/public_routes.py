"""Public passenger status API.

This module deliberately has no SQLAlchemy import, DB dependency, or dwell
engine import. A public request reads one sanitized JSON value from Redis only.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from redis import Redis
from redis.exceptions import RedisError

from backend.app.redis_client import get_redis_client

router = APIRouter(prefix="/api/public", tags=["public"])


class PublicTrainStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_doors_closing_at: str
    crowd_level: str
    coach_composition: list[str]
    platform_no: int
    predicted_arrival: str


@router.get("/train/{train_no}", response_model=PublicTrainStatus)
def get_public_train_status(
    train_no: str,
    cache: Redis = Depends(get_redis_client),
) -> PublicTrainStatus:
    """Return only the Redis snapshot; never fall back to PostgreSQL."""
    key = f"public:train:{train_no}:status"
    try:
        raw_snapshot = cache.get(key)
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Public status cache is temporarily unavailable",
        ) from exc

    if raw_snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No cached public status is available for this train",
        )

    try:
        # response_model + extra=forbid ensures no operational fields escape.
        payload = json.loads(raw_snapshot)
        return PublicTrainStatus.model_validate(payload)
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cached public status is invalid",
        ) from exc
