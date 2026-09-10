"""Pydantic 2 contracts shared by all agent nodes."""
from __future__ import annotations

from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from ..multimodal.models import MedicalMetric
from ..safety.models import RecipeCandidate, SafetyConstraint


class AgentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Intent(StrEnum):
    GENERAL_QA = "general_qa"
    PERSONALIZED_QA = "personalized_qa"
    RECIPE_SEARCH = "recipe_search"
    NUTRITION_ANALYSIS = "nutrition_analysis"
    MEAL_PLAN = "meal_plan"
    MEDICAL_DIET_ANALYSIS = "medical_diet_analysis"
    FOOD_IMAGE_SEARCH = "food_image_search"


class AgentName(StrEnum):
    MEMORY = "memory"
    RETRIEVAL = "retrieval"
    NUTRITION = "nutrition"
    PLANNER = "planner"
    DOCTOR = "doctor"
    ANSWER = "answer"


class TurnStatus(StrEnum):
    COMPLETED = "completed"
    NEEDS_CONFIRMATION = "needs_confirmation"
    NO_SAFE_RESULT = "no_safe_result"
    FAILED = "failed"


class Evidence(AgentModel):
    evidence_id: str
    title: str
    snippet: str
    source_ref: str
    score: float = 0
    recipe: RecipeCandidate | None = None


class NutritionResult(AgentModel):
    totals: dict[str, float] = Field(default_factory=dict)
    per_person: dict[str, dict[str, float]] = Field(default_factory=dict)
    deviations: dict[str, float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    precise: bool = False


class PlanResult(AgentModel):
    recipe_ids: list[str] = Field(default_factory=list)
    portions: dict[str, dict[str, float]] = Field(default_factory=dict)
    rationale: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DoctorResult(AgentModel):
    suggested_increases: list[str] = Field(default_factory=list)
    suggested_limits: list[str] = Field(default_factory=list)
    temporarily_avoid: list[str] = Field(default_factory=list)
    seek_medical_attention: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    needs_confirmation: bool = False
    clarification: str | None = None
    disclaimer: str = "仅提供饮食相关分析，不构成诊断、处方或用药建议。"


class AgentContext(AgentModel):
    turn_id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    profile_version: int = Field(ge=0)
    user_message: str = ""
    intent: Intent | None = None
    topic_keys: list[str] = Field(default_factory=list)
    effective_profile: dict[str, Any] = Field(default_factory=dict)
    participant_constraints: list[SafetyConstraint] = Field(default_factory=list)
    candidate_recipes: list[RecipeCandidate] = Field(default_factory=list)
    medical_metrics: list[MedicalMetric] = Field(default_factory=list)
    food_search_terms: list[str] = Field(default_factory=list)
    require_precise_nutrition: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


PayloadT = TypeVar("PayloadT")


class AgentResult(AgentModel, Generic[PayloadT]):
    agent: AgentName
    turn_id: str
    profile_id: str
    profile_version: int
    payload: PayloadT
    warnings: list[str] = Field(default_factory=list)


class TurnResult(AgentModel):
    turn_id: str
    profile_id: str
    profile_version: int
    intent: Intent
    status: TurnStatus
    answer: str
    recipe_ids: list[str] = Field(default_factory=list)
    clarification: str | None = None
    warnings: list[str] = Field(default_factory=list)
    agent_results: dict[AgentName, AgentResult[Any]] = Field(default_factory=dict)
