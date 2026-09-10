"""OpenAI-compatible embeddings and a Redis-backed vector cache."""
from __future__ import annotations

import hashlib
import inspect
import json
from collections.abc import Sequence

from .ports import OpenAIEmbeddingsClientPort, RedisJsonPort


class RedisEmbeddingCache:
    def __init__(self, redis: RedisJsonPort, *, namespace: str = "embedding") -> None:
        self._redis = redis
        self._namespace = namespace

    async def get_vector(self, key: str) -> Sequence[float] | None:
        payload = await self._redis.get(f"{self._namespace}:{key}")
        if payload is None:
            return None
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8")
        parsed = json.loads(payload)
        return [float(value) for value in parsed]

    async def set_vector(self, key: str, vector: Sequence[float], ttl_seconds: int) -> None:
        await self._redis.set(
            f"{self._namespace}:{key}", json.dumps(list(vector), separators=(",", ":")), ex=ttl_seconds
        )


class OpenAICompatibleEmbeddingAdapter:
    """No API key or connection is created here; the configured client is injected."""

    def __init__(
        self,
        client: OpenAIEmbeddingsClientPort,
        *,
        model: str,
        cache=None,
        cache_ttl_seconds: int = 86400,
    ) -> None:
        self._client = client
        self._model = model
        self._cache = cache
        self._ttl = cache_ttl_seconds

    async def embed(self, text: str) -> Sequence[float]:
        normalized = " ".join(text.split())
        key = hashlib.sha256(f"{self._model}\0{normalized}".encode()).hexdigest()
        if self._cache is not None:
            cached = await self._cache.get_vector(key)
            if cached is not None:
                return cached
        response = self._client.embeddings.create(model=self._model, input=normalized)
        if inspect.isawaitable(response):
            response = await response
        vector = [float(value) for value in response.data[0].embedding]
        if self._cache is not None:
            await self._cache.set_vector(key, vector, self._ttl)
        return vector
