"""Redis-backed state store using the asyncio client."""
from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any
import json


async def _call(method, *args):
    result = method(*args)
    if inspect.isawaitable(result):
        return await result
    return result


@dataclass
class RedisStateStore:
    client: Any | None

    async def health(self) -> bool:
        if self.client is None:
            return False
        try:
            return bool(await _call(self.client.ping))
        except Exception:
            return False

    async def close(self) -> None:
        if self.client is None:
            return
        close = getattr(self.client, "aclose", None) or getattr(self.client, "close")
        await _call(close)

    async def get_json(self, key: str) -> Any | None:
        if self.client is None:
            return None
        value = await _call(self.client.get, key)
        if value is None:
            return None
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        return json.loads(value)

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        if self.client is None:
            return
        await self.client.set(key, json.dumps(value, ensure_ascii=False, default=str), ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        if self.client is not None:
            await _call(self.client.delete, key)

    async def claim_idempotency(self, key: str, ttl_seconds: int) -> bool:
        if self.client is None:
            return True
        return bool(await self.client.set(key, "1", ex=ttl_seconds, nx=True))


def create_redis_client(settings) -> Any:
    from redis.asyncio import from_url

    return from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=settings.REDIS_CONNECT_TIMEOUT_SECONDS,
        socket_timeout=settings.REDIS_SOCKET_TIMEOUT_SECONDS,
        max_connections=settings.REDIS_MAX_CONNECTIONS,
    )
