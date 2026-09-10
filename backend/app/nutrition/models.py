"""Nutrition values retain missingness, basis, provenance, and confidence."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NutritionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NutrientValues(NutritionModel):
    energy_kcal: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    fiber_g: float | None = Field(default=None, ge=0)
    sodium_mg: float | None = Field(default=None, ge=0)
    micronutrients: dict[str, float | None] = Field(default_factory=dict)


class NutrientReference(NutritionModel):
    basis: Literal["per_100g", "per_serving"]
    basis_amount_g: float = Field(gt=0)
    values: NutrientValues
    source: str = Field(min_length=1)
    version: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class IngredientPortion(NutritionModel):
    ingredient_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    gross_weight_g: float = Field(ge=0)
    edible_ratio: float = Field(default=1.0, ge=0, le=1)
    reference: NutrientReference | None = None

    @property
    def edible_weight_g(self) -> float:
        return self.gross_weight_g * self.edible_ratio


class NutritionContribution(NutritionModel):
    ingredient_id: str
    edible_weight_g: float = Field(ge=0)
    scale_factor: float = Field(ge=0)
    values: NutrientValues
    source: str | None = None
    version: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    estimated: bool = False
    missing_fields: list[str] = Field(default_factory=list)


class NutritionReport(NutritionModel):
    values: NutrientValues
    edible_weight_g: float = Field(ge=0)
    contributions: list[NutritionContribution] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    versions: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)
    estimated: bool = False
    missing_fields: list[str] = Field(default_factory=list)


NUTRIENT_FIELDS = ("energy_kcal", "protein_g", "fat_g", "carbs_g", "fiber_g", "sodium_mg")
