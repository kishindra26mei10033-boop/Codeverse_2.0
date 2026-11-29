"""Redis client factory and non-fatal connectivity checks."""

from __future__ import annotations

import logging
import os

import redis
from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0").strip()
_redis_client: Redis | None = None


def get_redis_client() -> Redis:
    """Return the shared Redis client.

    redis-py supports both ``redis://`` and ``rediss://`` URLs. Connections
    are lazy, so creating this client does not require Redis to be online.
    ``rediss://`` automatically enables TLS.
    """
    global _redis_client

    if _redis_client is None:
        try:
            _redis_client = redis.Redis.from_url(
                REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                health_check_interval=30,
                retry_on_timeout=True,
            )
        except (RedisError, OSError, ValueError) as exc:
            logger.exception("Could not initialize Redis client: %s", exc)
            raise

    return _redis_client


def check_redis_connection() -> bool:
    """Return whether Redis responds to PING without crashing health checks."""
    try:
        return bool(get_redis_client().ping())
    except (RedisError, OSError, ValueError) as exc:
        logger.warning("Redis health check failed: %s", exc)
        return False


def close_redis_connection() -> None:
    """Close the shared Redis connection pool during application shutdown."""
    global _redis_client

    if _redis_client is not None:
        try:
            _redis_client.close()
        except (RedisError, OSError) as exc:
            logger.warning("Redis connection cleanup failed: %s", exc)
        finally:
            _redis_client = None
