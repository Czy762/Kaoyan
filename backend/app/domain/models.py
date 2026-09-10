"""Canonical, persistence-agnostic diet domain models."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DomainModel(BaseModel):
    """Strict base model that prevents legacy input aliases from being ignored."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, validate_assignment=True)


class NutritionBasis(DomainModel):
    """Nutrient values together with the reference amount and provenance."""

    basis_type: Literal["per_100g", "per_serving", "per_recipe"]
    basis_amount_g: float = Field(gt=0)
    source: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    calories_kcal: float = Field(default=0, ge=0)
    protein_g: float = Field(default=0, ge=0)
    fat_g: float = Field(default=0, ge=0)
    carbohydrate_g: float = Field(default=0, ge=0)
    dietary_fiber_g: float = Field(default=0, ge=0)
    sodium_mg: float = Field(default=0, ge=0)


class Recipe(DomainModel):
    """A recipe identified exclusively by its canonical ``recipe_id``."""

    recipe_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    nutrition: NutritionBasis
    ingredients: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    cuisine: str = ""
    category: str = ""
    suitable_for: list[str] = Field(default_factory=list)
    forbidden_conditions: list[str] = Field(default_factory=list)
    is_enabled: bool = True


class Profile(DomainModel):
    """An owner-scoped health profile using explicit metric units."""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    age: int | None = Field(default=None, ge=0)
    sex: str | None = None
    height_cm: float | None = Field(default=None, gt=0)
    weight_kg: float | None = Field(default=None, gt=0)
    indicators: dict[str, Any] = Field(default_factory=dict)
    chronic_conditions: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
    preferences: dict[str, Any] = Field(default_factory=dict)
    nutrition_goals: dict[str, Any] = Field(default_factory=dict)


class MemoryItem(DomainModel):
    """A single durable conversation-memory fact."""

    id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    kind: str = "fact"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationState(DomainModel):
    """The owner-scoped state needed to continue a conversation."""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    profile_ids: list[str] = Field(default_factory=list)
    memory_items: list[MemoryItem] = Field(default_factory=list)
    state: dict[str, Any] = Field(default_factory=dict)


class MealPlan(DomainModel):
    """A generated meal plan and the recipe choices it contains."""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    profile_ids: list[str] = Field(default_factory=list)
    recipe_ids: list[str] = Field(default_factory=list)
    meal_type: str = ""
    total_nutrition: dict[str, float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class MedicalReport(DomainModel):
    """A structured, profile-scoped medical summary used for dietary decisions."""

    id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    conditions: list[str] = Field(default_factory=list)
    indicators: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)
