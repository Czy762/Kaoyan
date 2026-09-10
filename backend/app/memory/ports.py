"""Persistence-independent memory ports."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .models import MemoryItem, PromotionProposal, WorkingMemory


class DurableMemoryStore(Protocol):
    async def list_for_profile(self, profile_id: str, profile_version: int) -> list[MemoryItem]: ...

    async def save_candidate(self, item: MemoryItem) -> MemoryItem: ...

    async def save_promotion_proposal(self, proposal: PromotionProposal) -> PromotionProposal: ...


class WorkingMemoryStore(Protocol):
    async def get(self, conversation_id: str, profile_id: str) -> WorkingMemory | None: ...

    async def put(self, memory: WorkingMemory, ttl_seconds: int) -> None: ...

    async def delete(self, conversation_id: str, profile_id: str) -> None: ...


class JsonKeyValueStore(Protocol):
    async def get(self, key: str) -> str | bytes | None: ...

    async def set(self, key: str, value: str, *, ex: int) -> object: ...

    async def delete(self, key: str) -> object: ...


class MemoryServicePort(Protocol):
    async def snapshot(
        self,
        *,
        profile_id: str,
        profile_version: int,
        conversation_id: str,
        topic_keys: Sequence[str],
    ): ...
