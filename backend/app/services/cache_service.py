"""Cache service for Redis session state."""
from __future__ import annotations
import json
import logging
from typing import Any, Optional
import redis

from ..core.config import settings

logger = logging.getLogger(__name__)


class CacheService:
    """Redis cache service for session state."""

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

    async def rate_limit_incr(self, key: str, window_seconds: int) -> int:
        """对 key 计数（窗口内自增），返回当前计数；Redis 不可用时返回 0（不拦截）。"""
        if not self._connected or not self._client:
            return 0
        try:
            pipe = self._client.pipeline()
            pipe.incr(key)
            pipe.expire(key, window_seconds)
            results = pipe.execute()
            return int(results[0] or 0)
        except Exception:
            return 0

    async def rate_limit_reset(self, key: str) -> None:
        """清零限流计数（登录成功后调用）。"""
        if not self._connected or not self._client:
            return
        try:
            self._client.delete(key)
        except Exception:
            pass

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

    async def mark_password_changed(self, user_id: str) -> None:
        """记录改密时间，用于让该用户此前签发的 token 立即失效。

        TTL 取 token 有效期：超过这个时间的旧 token 自身也已过期，无需再记。
        """
        if not self._connected or not self._client:
            return
        try:
            import time

            ttl = max(int(settings.ACCESS_TOKEN_EXPIRE_MINUTES), 1) * 60
            self._client.setex(f"pwdchg:{user_id}", ttl, str(int(time.time())))
        except Exception as e:
            logger.error(f"Failed to mark password changed: {e}")

    async def get_password_changed(self, user_id: str) -> int | None:
        """返回该用户最近一次改密的 unix 时间戳；无记录返回 None。"""
        if not self._connected or not self._client:
            return None
        try:
            value = self._client.get(f"pwdchg:{user_id}")
            return int(value) if value else None
        except Exception:
            return None

# Global cache instance
cache = CacheService()
