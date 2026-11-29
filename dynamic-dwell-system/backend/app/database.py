"""SQLAlchemy engine and request-scoped database session management."""

from __future__ import annotations

import os
from collections.abc import Generator
from urllib.parse import urlparse

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def normalize_database_url(url: str) -> str:
    """Normalize legacy PostgreSQL URLs accepted by hosting providers."""
    url = url.strip()
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


DATABASE_URL = normalize_database_url(
    os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/dynamic_dwell",
    )
)

_engine_kwargs: dict[str, object] = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}

if DATABASE_URL.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
elif DATABASE_URL.startswith(("postgresql://", "postgresql+")):
    hostname = (urlparse(DATABASE_URL).hostname or "").lower()

    # `postgres` is the hostname used by this project's local Docker Compose
    # network. Like localhost, it points to the local development database,
    # which does not enable PostgreSQL SSL by default.
    local_hosts = {"localhost", "127.0.0.1", "::1", "postgres"}
    if hostname not in local_hosts:
        _engine_kwargs["connect_args"] = {"sslmode": "require"}


engine: Engine = create_engine(DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield one SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_schema() -> None:
    """Create tables for local/demo bootstrapping.

    Production schema evolution should use reviewed Alembic migrations rather
    than relying on ``create_all`` for ongoing schema changes.
    """
    from backend.app.models.db_models import Base

    Base.metadata.create_all(bind=engine)
