"""Redis-compatible working-memory adapter over an injected JSON key/value client."""
from __future__ import annotations

from .models import WorkingMemory
from .ports import JsonKeyValueStore


class RedisWorkingMemoryStore:
    def __init__(self, client: JsonKeyValueStore, *, namespace: str = "diet:working-memory") -> None:
        self._client = client
        self._namespace = namespace.rstrip(":")

    def _key(self, conversation_id: str, profile_id: str) -> str:
        return f"{self._namespace}:{profile_id}:{conversation_id}"

    async def get(self, conversation_id: str, profile_id: str) -> WorkingMemory | None:
        payload = await self._client.get(self._key(conversation_id, profile_id))
        if payload is None:
            return None
        return WorkingMemory.model_validate_json(payload)

    async def put(self, memory: WorkingMemory, ttl_seconds: int) -> None:
        await self._client.set(
            self._key(memory.conversation_id, memory.profile_id),
            memory.model_dump_json(),
            ex=ttl_seconds,
        )

    async def delete(self, conversation_id: str, profile_id: str) -> None:
        await self._client.delete(self._key(conversation_id, profile_id))
