"""Deterministic calculation from declared values and actual edible grams."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from .models import (
    NUTRIENT_FIELDS,
    IngredientPortion,
    NutrientReference,
    NutrientValues,
    NutritionContribution,
    NutritionReport,
)


def _scale_values(values: NutrientValues, factor: float) -> NutrientValues:
    regular = {
        field: (getattr(values, field) * factor if getattr(values, field) is not None else None)
        for field in NUTRIENT_FIELDS
    }
    micro = {
        key: (value * factor if value is not None else None)
        for key, value in values.micronutrients.items()
    }
    return NutrientValues(**regular, micronutrients=micro)


class NutritionCalculator:
    """Never substitutes zero for absent nutrient observations."""

    def calculate(self, ingredients: Sequence[IngredientPortion]) -> NutritionReport:
        contributions = [self.contribution(item) for item in ingredients]
        values, aggregate_missing = self._aggregate(contributions)
        known_confidences = [item.confidence for item in contributions if item.confidence is not None]
        missing = sorted(
            set(aggregate_missing).union(*(set(item.missing_fields) for item in contributions))
        )
        return NutritionReport(
            values=values,
            edible_weight_g=sum(item.edible_weight_g for item in ingredients),
            contributions=contributions,
            sources=sorted({item.source for item in contributions if item.source}),
            versions=sorted({item.version for item in contributions if item.version}),
            confidence=min(known_confidences) if known_confidences else None,
            estimated=bool(missing) or any(item.estimated for item in contributions),
            missing_fields=missing,
        )

    def contribution(self, ingredient: IngredientPortion) -> NutritionContribution:
        edible_g = ingredient.edible_weight_g
        reference = ingredient.reference
        if reference is None:
            return NutritionContribution(
                ingredient_id=ingredient.ingredient_id,
                edible_weight_g=edible_g,
                scale_factor=0,
                values=NutrientValues(),
                estimated=True,
                missing_fields=list(NUTRIENT_FIELDS),
            )
        denominator = 100.0 if reference.basis == "per_100g" else reference.basis_amount_g
        factor = edible_g / denominator
        values = _scale_values(reference.values, factor)
        missing = [field for field in NUTRIENT_FIELDS if getattr(values, field) is None]
        missing.extend(f"micronutrients.{key}" for key, value in values.micronutrients.items() if value is None)
        return NutritionContribution(
            ingredient_id=ingredient.ingredient_id,
            edible_weight_g=edible_g,
            scale_factor=factor,
            values=values,
            source=reference.source,
            version=reference.version,
            confidence=reference.confidence,
            estimated=reference.confidence < 1 or bool(missing),
            missing_fields=sorted(missing),
        )

    def scale_reference(self, reference: NutrientReference, actual_edible_g: float) -> NutritionReport:
        ingredient = IngredientPortion(
            ingredient_id="reference",
            name="reference",
            gross_weight_g=actual_edible_g,
            edible_ratio=1,
            reference=reference,
        )
        return self.calculate([ingredient])

    @staticmethod
    def _aggregate(contributions: Sequence[NutritionContribution]) -> tuple[NutrientValues, list[str]]:
        totals: dict[str, float | None] = {}
        missing: list[str] = []
        for field in NUTRIENT_FIELDS:
            observations = [getattr(item.values, field) for item in contributions]
            known = [value for value in observations if value is not None]
            totals[field] = sum(known) if known else None
            if not known or len(known) != len(observations):
                missing.append(field)
        micro_keys = sorted(
            {key for item in contributions for key in item.values.micronutrients}
        )
        micro: dict[str, float | None] = {}
        for key in micro_keys:
            observations = [item.values.micronutrients.get(key) for item in contributions]
            known = [value for value in observations if value is not None]
            micro[key] = sum(known) if known else None
            if not known or len(known) != len(observations):
                missing.append(f"micronutrients.{key}")
        return NutrientValues(**totals, micronutrients=micro), missing
