"""Planning requests, selections, nutrition accounting, and constraint ledgers."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from ..nutrition.models import NutritionReport
from ..retrieval.models import CandidateRecipe
from ..safety.models import SafetyConstraint


class PlanningModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConstraintKind(StrEnum):
    HARD = "hard"
    SOFT = "soft"


class LedgerEntry(PlanningModel):
    constraint: str
    kind: ConstraintKind
    satisfied: bool
    score: float = 0
    details: str = ""
    heuristic_version: str | None = None


class NutritionTarget(PlanningModel):
    target: float = Field(ge=0)
    importance: float = Field(default=1, ge=0)


class PersonPlanningProfile(PlanningModel):
    person_id: str = Field(min_length=1)
    safety: SafetyConstraint
    nutrition_targets: dict[str, NutritionTarget] = Field(default_factory=dict)
    preferred_terms: frozenset[str] = frozenset()
    disliked_terms: frozenset[str] = frozenset()
    max_prep_minutes: int | None = Field(default=None, ge=0)
    recent_recipe_ids: frozenset[str] = frozenset()
    portion_weights_g: dict[str, float] = Field(default_factory=dict)


class SinglePlanRequest(PlanningModel):
    participant: PersonPlanningProfile
    candidates: list[CandidateRecipe]
    recipe_count: int = Field(default=3, ge=1, le=20)


class MultiPlanRequest(PlanningModel):
    participants: list[PersonPlanningProfile] = Field(min_length=1)
    candidates: list[CandidateRecipe]
    recipe_count: int = Field(default=4, ge=1, le=20)


class RecipeSelection(PlanningModel):
    recipe_id: str
    portions_g: dict[str, float] = Field(default_factory=dict)
    score: float = 0


class PlanFailure(PlanningModel):
    code: str
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class MealPlanningResult(PlanningModel):
    feasible: bool
    selections: list[RecipeSelection] = Field(default_factory=list)
    per_person_nutrition: dict[str, NutritionReport] = Field(default_factory=dict)
    constraint_ledger: list[LedgerEntry] = Field(default_factory=list)
    failures: list[PlanFailure] = Field(default_factory=list)
    optimizer: str
    heuristic_version: str
