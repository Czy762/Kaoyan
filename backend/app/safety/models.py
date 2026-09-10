"""Typed safety constraints and validation results."""
from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SafetyModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConstraintStatus(StrEnum):
    CONFIRMED = "confirmed"
    UNCERTAIN = "uncertain"
    UNKNOWN = "unknown"


class SafetyConstraint(SafetyModel):
    subject_id: str
    allergens: set[str] = Field(default_factory=set)
    forbidden_ingredients: set[str] = Field(default_factory=set)
    forbidden_conditions: set[str] = Field(default_factory=set)
    disabled_recipe_ids: set[str] = Field(default_factory=set)
    status: ConstraintStatus = ConstraintStatus.CONFIRMED


class EffectiveConstraints(SafetyModel):
    participant_ids: tuple[str, ...] = ()
    allergens: frozenset[str] = frozenset()
    forbidden_ingredients: frozenset[str] = frozenset()
    forbidden_conditions: frozenset[str] = frozenset()
    disabled_recipe_ids: frozenset[str] = frozenset()
    complete: bool = True


class RecipeCandidate(SafetyModel):
    recipe_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    ingredients: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
    forbidden_conditions: list[str] = Field(default_factory=list)
    is_enabled: bool | None = None
    safety_complete: bool = False
    nutrition: dict[str, float] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SafetyIssue(SafetyModel):
    code: str
    message: str
    recipe_id: str | None = None
    blocking: bool = True


class SafetyValidation(SafetyModel):
    accepted: list[RecipeCandidate] = Field(default_factory=list)
    rejected_recipe_ids: list[str] = Field(default_factory=list)
    issues: list[SafetyIssue] = Field(default_factory=list)

    @property
    def allowed_recipe_ids(self) -> frozenset[str]:
        return frozenset(recipe.recipe_id for recipe in self.accepted)

    @property
    def safe(self) -> bool:
        return not any(issue.blocking for issue in self.issues)
