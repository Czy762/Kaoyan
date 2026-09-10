"""Serializable period-plan state and change records."""
from __future__ import annotations

from datetime import date, datetime, timezone
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..retrieval.models import CandidateRecipe
from ..safety.models import EffectiveConstraints


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PeriodModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MealLockStatus(StrEnum):
    UNLOCKED = "unlocked"
    LOCKED = "locked"
    BLOCKED_BY_SAFETY = "blocked_by_safety"


class PlannedMeal(PeriodModel):
    slot_id: str
    day: date
    meal_type: str
    recipe_id: str
    portion_weights_g: dict[str, float] = Field(default_factory=dict)
    cooking_method: str = ""
    food_groups: frozenset[str] = frozenset()
    energy_kcal: float | None = Field(default=None, ge=0)
    lock_status: MealLockStatus = MealLockStatus.UNLOCKED
    lock_reason: str | None = None
    requires_confirmation: bool = False


class PlanVersion(PeriodModel):
    version: int = Field(ge=1)
    parent_version: int | None = Field(default=None, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    reason: str
    changed_slot_ids: list[str] = Field(default_factory=list)
    heuristic_version: str = "period-soft-heuristics-v1"


class Checkin(PeriodModel):
    checkin_id: str
    profile_id: str
    observed_at: datetime = Field(default_factory=utc_now)
    adherence: float | None = Field(default=None, ge=0, le=1)
    energy_level: int | None = Field(default=None, ge=1, le=5)
    hunger_level: int | None = Field(default=None, ge=1, le=5)
    notes: str = ""
    structured: dict[str, Any] = Field(default_factory=dict)
    confirmed_for_memory: bool = False


class NutritionTrendPoint(PeriodModel):
    day: date
    planned_energy_kcal: float | None = Field(default=None, ge=0)
    adherence: float | None = Field(default=None, ge=0, le=1)
    estimated: bool = False


class PeriodPlan(PeriodModel):
    plan_id: str
    owner_id: str
    duration_days: Literal[3, 7, 30]
    start_date: date
    meals: list[PlannedMeal] = Field(default_factory=list)
    current_version: int = Field(default=1, ge=1)
    versions: list[PlanVersion] = Field(default_factory=list)
    checkins: list[Checkin] = Field(default_factory=list)
    nutrition_trends: list[NutritionTrendPoint] = Field(default_factory=list)
    soft_objective_scores: dict[str, float] = Field(default_factory=dict)


class PeriodPlanRequest(PeriodModel):
    plan_id: str
    owner_id: str
    duration_days: Literal[3, 7, 30]
    start_date: date
    meal_types: tuple[str, ...] = ("breakfast", "lunch", "dinner")
    participant_ids: tuple[str, ...]
    candidates: list[CandidateRecipe]


class ReplanRequest(PeriodModel):
    plan: PeriodPlan
    candidates: list[CandidateRecipe]
    constraints: EffectiveConstraints
    affected_slot_ids: frozenset[str] = frozenset()
    affected_recipe_ids: frozenset[str] = frozenset()
    now: datetime = Field(default_factory=utc_now)
    reason: str = "checkin"


class ReplanResult(PeriodModel):
    plan: PeriodPlan
    changed_slot_ids: list[str] = Field(default_factory=list)
    blocked_slot_ids: list[str] = Field(default_factory=list)
    failures: list[dict[str, Any]] = Field(default_factory=list)


class CheckinMemoryProposal(PeriodModel):
    proposal_id: str
    profile_id: str
    checkin_id: str
    content: str
    structured_value: dict[str, Any] = Field(default_factory=dict)
    status: Literal["proposed", "confirmed"] = "proposed"
    requires_user_confirmation: bool = True
