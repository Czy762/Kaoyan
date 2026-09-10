"""Typed three-layer memory records."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import IntEnum, StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MemoryKind(StrEnum):
    STUDY_CONSTRAINT = "study_constraint"
    GOAL = "goal"
    RECENT_CHANGE = "recent_change"
    CURRENT_TASK = "current_task"
    STABLE_PREFERENCE = "stable_preference"


class ConfirmationStatus(StrEnum):
    CANDIDATE = "candidate"
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class MemoryPriority(IntEnum):
    STABLE_PREFERENCE = 10
    CURRENT_TASK = 20
    RECENT_CHANGE = 30
    CONFIRMED_GOAL = 40
    STUDY_CONSTRAINT = 50


class MemoryItem(MemoryModel):
    memory_id: str
    profile_id: str
    kind: MemoryKind
    content: str
    structured_value: dict[str, Any] = Field(default_factory=dict)
    source_type: str
    source_ref: str
    observed_at: datetime = Field(default_factory=utc_now)
    valid_from: datetime = Field(default_factory=utc_now)
    expires_at: datetime | None = None
    confidence: float = Field(ge=0, le=1)
    confirmation_status: ConfirmationStatus = ConfirmationStatus.CANDIDATE
    sensitivity: str = "normal"
    version: int = Field(default=1, ge=1)
    topic_keys: frozenset[str] = frozenset()


class PromotionProposal(MemoryModel):
    proposal_id: str
    profile_id: str
    kind: MemoryKind
    normalized_value: str
    supporting_memory_ids: tuple[str, ...]
    consistent_confirmations: int = Field(ge=3)
    requires_user_confirmation: bool = True
    status: ConfirmationStatus = ConfirmationStatus.PROPOSED


class WorkingMemory(MemoryModel):
    conversation_id: str
    profile_id: str
    profile_version: int = Field(ge=0)
    turn_id: str
    current_task: str | None = None
    confirmed_constraints: dict[str, Any] = Field(default_factory=dict)
    pending_confirmations: list[dict[str, Any]] = Field(default_factory=list)
    locked_item_ids: list[str] = Field(default_factory=list)
    current_plan_version: int | None = None
    state: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=utc_now)


class MemorySnapshot(MemoryModel):
    profile_id: str
    profile_version: int
    effective_items: list[MemoryItem] = Field(default_factory=list)
    long_term: list[MemoryItem] = Field(default_factory=list)
    recent: list[MemoryItem] = Field(default_factory=list)
    archived: list[MemoryItem] = Field(default_factory=list)
    working: WorkingMemory | None = None
    promotion_proposals: list[PromotionProposal] = Field(default_factory=list)
