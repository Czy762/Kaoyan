"""Three-layer memory assembly without concrete database dependencies."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

from .models import ConfirmationStatus, MemoryItem, MemoryKind, MemorySnapshot
from .policy import build_promotion_proposals, recency_weight, select_relevant
from .ports import DurableMemoryStore, WorkingMemoryStore


class MemoryService:
    def __init__(self, durable: DurableMemoryStore, working: WorkingMemoryStore) -> None:
        self._durable = durable
        self._working = working

    async def snapshot(
        self,
        *,
        profile_id: str,
        profile_version: int,
        conversation_id: str,
        topic_keys: Sequence[str],
    ) -> MemorySnapshot:
        loaded = await self._durable.list_for_profile(profile_id, profile_version)
        items = [item for item in loaded if item.profile_id == profile_id]
        working = await self._working.get(conversation_id, profile_id)
        if working is not None and working.profile_version != profile_version:
            working = None

        now = datetime.now(timezone.utc)
        long_term = [
            item
            for item in items
            if item.confirmation_status == ConfirmationStatus.CONFIRMED
            and item.kind != MemoryKind.RECENT_CHANGE
        ]
        recent_all = [item for item in items if item.kind == MemoryKind.RECENT_CHANGE]
        relevant_recent_ids = {item.memory_id for item in select_relevant(recent_all, topic_keys, now=now)}
        recent = [item for item in recent_all if item.memory_id in relevant_recent_ids]
        archived = [item for item in recent_all if recency_weight(item.observed_at, now) == 0]
        proposals = build_promotion_proposals(recent_all)
        return MemorySnapshot(
            profile_id=profile_id,
            profile_version=profile_version,
            effective_items=select_relevant(items, topic_keys, now=now),
            long_term=select_relevant(long_term, topic_keys, now=now),
            recent=recent,
            archived=archived,
            working=working,
            promotion_proposals=proposals,
        )
