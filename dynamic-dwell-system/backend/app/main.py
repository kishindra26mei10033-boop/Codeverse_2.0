"""FastAPI entry point for the Integrated Dynamic Dwell prototype."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.crm_routes import router as crm_router
from backend.app.api.ops_routes import router as ops_router
from backend.app.api.public_routes import router as public_router
from backend.app.auth import validate_security_config, websocket_token_valid
from backend.app.database import create_schema, engine
from backend.app.redis_client import check_redis_connection, close_redis_connection
from backend.app.websocket_manager import websocket_manager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize required application resources and clean them up on exit."""
    validate_security_config()
    create_schema()

    # Retain the existing in-app demo seeding option used by local Compose.
    if os.getenv("SEED_DEMO_DATA", "false").strip().lower() == "true":
        from backend.seed_demo import seed_demo_data

        seed_demo_data()

    # Do not ping Redis here: Redis may be temporarily unavailable during
    # startup. The app should still start and report dependency status at
    # /health; request handlers can retry when Redis becomes available.
    yield

    close_redis_connection()
    engine.dispose()


app = FastAPI(
    title="Integrated Dynamic Dwell Time and Passenger Alert System",
    version="2.0.0",
    description=(
        "Phase 2 prototype: PostgreSQL persistence, Redis public snapshots, "
        "telemetry fusion, internal operations and Section Controller APIs. "
        "This service provides decision support only; it does not control train movement."
    ),
    lifespan=lifespan,
)


# Render and other hosts can supply a comma-separated list of frontend origins.
_origins_setting = os.getenv("ALLOWED_ORIGINS", "*").strip()
if not _origins_setting or _origins_setting == "*":
    allowed_origins = ["*"]
else:
    allowed_origins = [
        origin.strip()
        for origin in _origins_setting.split(",")
        if origin.strip()
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=[
        "Content-Type",
        "X-Ops-API-Key",
        "X-CRM-API-Key",
        "X-Station-Master-Key",
        "X-Guard-Key",
    ],
)

app.include_router(public_router)
app.include_router(ops_router)
app.include_router(crm_router)


def _database_is_available() -> bool:
    """Check PostgreSQL with a lightweight query."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, OSError, ValueError) as exc:
        logger.warning("Database health check failed: %s", exc)
        return False


@app.get("/health", tags=["health"])
@app.get("/healthz", tags=["health"])
def health() -> JSONResponse:
    """Report PostgreSQL and Redis status for hosting-platform health checks."""
    database_ok = _database_is_available()
    redis_ok = check_redis_connection()
    healthy = database_ok and redis_ok

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "ok" if healthy else "degraded",
            "database": "connected" if database_ok else "unavailable",
            "redis": "connected" if redis_ok else "unavailable",
        },
    )


@app.websocket("/ws/ops/{station_code}")
async def station_ops_websocket(
    websocket: WebSocket,
    station_code: str,
    token: str | None = Query(default=None),
) -> None:
    if not websocket_token_valid(token, cab=False):
        await websocket.close(code=1008, reason="Unauthorized")
        return

    channel = f"ops:{station_code}"
    await websocket_manager.connect(channel, websocket)
    try:
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        websocket_manager.disconnect(channel, websocket)


@app.websocket("/ws/cab/{train_no}")
async def cab_websocket(
    websocket: WebSocket,
    train_no: str,
    token: str | None = Query(default=None),
) -> None:
    if not websocket_token_valid(token, cab=True):
        await websocket.close(code=1008, reason="Unauthorized")
        return

    channel = f"cab:{train_no}"
    await websocket_manager.connect(channel, websocket)
    try:
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        websocket_manager.disconnect(channel, websocket)
