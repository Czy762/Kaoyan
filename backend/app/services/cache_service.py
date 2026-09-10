"""Cache service for Redis session and meal plan caching."""
from __future__ import annotations
import json
import logging
from typing import Any, Optional
import redis

from ..core.config import settings

logger = logging.getLogger(__name__)


class CacheService:
    """Redis cache service for session state and meal plans."""

    def __init__(self) -> None:
        self._client: Optional[redis.Redis] = None
        self._connected = False

    async def connect(self) -> None:
        """Connect to Redis."""
        try:
            self._client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=5,
            )
            # Test connection
            self._client.ping()
            self._connected = True
            logger.info(f"Connected to Redis at {settings.REDIS_HOST}:{settings.REDIS_PORT}")
        except Exception as e:
            self._connected = False
            self._client = None
            logger.warning(f"Failed to connect to Redis: {e}")

    async def ping(self) -> bool:
        """Check if Redis is connected."""
        if not self._connected or not self._client:
            return False
        try:
            return self._client.ping()
        except Exception:
            return False

    async def close(self) -> None:
        """Close Redis connection."""
        if self._client:
            try:
                self._client.close()
                logger.info("Redis connection closed")
            except Exception as e:
                logger.warning(f"Error closing Redis connection: {e}")
            finally:
                self._client = None
                self._connected = False

    async def get_session(self, session_key: str) -> Optional[dict]:
        """Get session data from cache."""
        if not self._connected or not self._client:
            return None
        try:
            data = self._client.get(f"session:{session_key}")
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get session {session_key}: {e}")
            return None

    async def set_session(self, session_key: str, data: dict) -> None:
        """Save session data to cache."""
        if not self._connected or not self._client:
            return
        try:
            self._client.setex(
                f"session:{session_key}",
                settings.CACHE_TTL_SECONDS,
                json.dumps(data, ensure_ascii=False),
            )
        except Exception as e:
            logger.error(f"Failed to set session {session_key}: {e}")

    async def get_plan(self, plan_id: str) -> Optional[dict]:
        """Get meal plan from cache."""
        if not self._connected or not self._client:
            return None
        try:
            data = self._client.get(f"plan:{plan_id}")
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get plan {plan_id}: {e}")
            return None

    async def set_plan(self, plan_id: str, data: dict) -> None:
        """Save meal plan to cache."""
        if not self._connected or not self._client:
            return
        try:
            self._client.setex(
                f"plan:{plan_id}",
                settings.CACHE_TTL_SECONDS,
                json.dumps(data, ensure_ascii=False),
            )
        except Exception as e:
            logger.error(f"Failed to set plan {plan_id}: {e}")

    async def is_token_blacklisted(self, token: str) -> bool:
        """Check if token is blacklisted."""
        if not self._connected or not self._client:
            return False
        try:
            return self._client.get(f"blacklist:{token}") is not None
        except Exception as e:
            logger.error(f"Failed to check token blacklist: {e}")
            return False

    async def blacklist_token(self, token: str) -> None:
        """Add token to blacklist."""
        if not self._connected or not self._client:
            return
        try:
            self._client.setex(
                f"blacklist:{token}",
                settings.CACHE_TTL_SECONDS,
                "1",
            )
        except Exception as e:
            logger.error(f"Failed to blacklist token: {e}")

    async def invalidate_plan(self, plan_id: str) -> None:
        """Remove plan from cache."""
        if not self._connected or not self._client:
            return
        try:
            self._client.delete(f"plan:{plan_id}")
        except Exception as e:
            logger.error(f"Failed to invalidate plan {plan_id}: {e}")


# Global cache instance
cache = CacheService()
