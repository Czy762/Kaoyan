"""Mongo persistence adapter for durable memory records."""
from __future__ import annotations

from typing import Any

from ..memory.models import MemoryItem, PromotionProposal


class MongoDurableMemoryStore:
    def __init__(self, collection: Any) -> None:
        self._collection = collection

    async def list_for_profile(self, profile_id: str, profile_version: int) -> list[MemoryItem]:
        cursor = self._collection.find({
            "profile_id": profile_id,
            "document_type": {"$ne": "promotion_proposal"},
            "$or": [{"profile_version": {"$lte": profile_version}}, {"profile_version": {"$exists": False}}],
        }).sort("observed_at", -1)
        return [MemoryItem.model_validate({key: value for key, value in item.items() if key != "_id" and key not in {"document_type", "profile_version", "updated_at"}}) async for item in cursor]

    async def save_candidate(self, item: MemoryItem) -> MemoryItem:
        payload = item.model_dump(mode="json")
        payload["document_type"] = "memory_item"
        await self._collection.replace_one({"memory_id": item.memory_id}, payload, upsert=True)
        return item

    async def save_promotion_proposal(self, proposal: PromotionProposal) -> PromotionProposal:
        payload = proposal.model_dump(mode="json")
        payload["document_type"] = "promotion_proposal"
        await self._collection.replace_one({"proposal_id": proposal.proposal_id}, payload, upsert=True)
        return proposal
