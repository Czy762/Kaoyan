"""Memory recency, promotion and relevance policies."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import datetime, timezone
from uuid import uuid4

from .models import ConfirmationStatus, MemoryItem, MemoryKind, MemoryPriority, PromotionProposal


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def recency_weight(observed_at: datetime, now: datetime | None = None) -> float:
    """0-7 days has full weight; days 8-30 decay linearly; older is archived."""
    current = _utc(now or datetime.now(timezone.utc))
    age_days = max(0.0, (current - _utc(observed_at)).total_seconds() / 86400)
    if age_days <= 7:
        return 1.0
    if age_days > 30:
        return 0.0
    return max(0.0, (30.0 - age_days) / 23.0)


def priority_for(item: MemoryItem) -> MemoryPriority:
    if item.kind == MemoryKind.STUDY_CONSTRAINT:
        return MemoryPriority.SAFETY
    if item.kind == MemoryKind.GOAL and item.confirmation_status == ConfirmationStatus.CONFIRMED:
        return MemoryPriority.CONFIRMED_GOAL
    if item.kind == MemoryKind.RECENT_CHANGE:
        return MemoryPriority.RECENT_CHANGE
    if item.kind == MemoryKind.CURRENT_TASK:
        return MemoryPriority.CURRENT_TASK
    return MemoryPriority.STABLE_PREFERENCE


def is_relevant(item: MemoryItem, topic_keys: Iterable[str]) -> bool:
    requested = {key.strip().lower() for key in topic_keys if key and key.strip()}
    if not requested:
        return item.kind in {MemoryKind.STUDY_CONSTRAINT, MemoryKind.GOAL}
    keys = {key.lower() for key in item.topic_keys}
    content = item.content.lower()
    return bool(keys & requested) or any(key in content for key in requested)


def select_relevant(
    items: Sequence[MemoryItem],
    topic_keys: Iterable[str],
    *,
    now: datetime | None = None,
    limit: int = 20,
) -> list[MemoryItem]:
    current = now or datetime.now(timezone.utc)
    eligible = [
        item
        for item in items
        if item.confirmation_status == ConfirmationStatus.CONFIRMED
        and (item.expires_at is None or _utc(item.expires_at) > _utc(current))
        and is_relevant(item, topic_keys)
        and (item.kind != MemoryKind.RECENT_CHANGE or recency_weight(item.observed_at, current) > 0)
    ]
    return sorted(
        eligible,
        key=lambda item: (int(priority_for(item)), recency_weight(item.observed_at, current), item.observed_at),
        reverse=True,
    )[:limit]


def build_promotion_proposals(items: Sequence[MemoryItem]) -> list[PromotionProposal]:
    """Three consistent confirmed observations create a proposal, never an automatic promotion."""
    groups: dict[tuple[str, MemoryKind, str], list[MemoryItem]] = {}
    for item in items:
        if item.confirmation_status != ConfirmationStatus.CONFIRMED:
            continue
        normalized = str(item.structured_value.get("normalized_value") or item.content).strip().lower()
        groups.setdefault((item.profile_id, item.kind, normalized), []).append(item)

    proposals: list[PromotionProposal] = []
    for (profile_id, kind, normalized), supporting in groups.items():
        distinct_sources = Counter(item.source_ref for item in supporting)
        if len(supporting) < 3 or len(distinct_sources) < 3:
            continue
        proposals.append(
            PromotionProposal(
                proposal_id=f"promotion-{uuid4().hex}",
                profile_id=profile_id,
                kind=kind,
                normalized_value=normalized,
                supporting_memory_ids=tuple(item.memory_id for item in supporting),
                consistent_confirmations=len(supporting),
            )
        )
    return proposals
