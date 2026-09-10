"""Versioned non-medical planning heuristics and portion nutrition helpers."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from ..nutrition.calculator import NutritionCalculator
from ..nutrition.models import IngredientPortion, NutrientReference, NutrientValues, NutritionReport
from ..retrieval.models import CandidateRecipe
from .models import PersonPlanningProfile

HEURISTIC_VERSION = "menu-soft-heuristics-v1"


def searchable_terms(recipe: CandidateRecipe) -> set[str]:
    return {
        value.lower()
        for value in [recipe.name, recipe.cuisine, recipe.category, *recipe.tags, *recipe.ingredients]
        if value
    }


def candidate_score(recipe: CandidateRecipe, people: Sequence[PersonPlanningProfile]) -> float:
    terms = searchable_terms(recipe)
    score = recipe.retrieval_score
    for person in people:
        score += 1.2 * len(terms & set(person.preferred_terms))
        score -= 1.5 * len(terms & set(person.disliked_terms))
        if recipe.recipe_id in person.recent_recipe_ids:
            score -= 2.0
        if person.max_prep_minutes is not None and recipe.prep_time_minutes is not None:
            over = max(0, recipe.prep_time_minutes - person.max_prep_minutes)
            score -= min(2.0, over / max(1, person.max_prep_minutes))
        if recipe.nutrition:
            for nutrient, target in person.nutrition_targets.items():
                actual = nutrition_value(recipe.nutrition, nutrient)
                if actual is not None and target.target > 0:
                    score += target.importance * max(-1, 1 - abs(actual - target.target) / target.target)
    return score


def nutrition_value(values: dict, key: str) -> float | None:
    aliases = {
        "energy_kcal": ("energy_kcal", "calories_kcal"),
        "carbs_g": ("carbs_g", "carbohydrate_g"),
        "fiber_g": ("fiber_g", "dietary_fiber_g"),
    }
    for candidate in aliases.get(key, (key,)):
        value = values.get(candidate)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _reference(recipe: CandidateRecipe) -> NutrientReference | None:
    data = recipe.nutrition
    if not data:
        return None
    basis_raw = data.get("basis", data.get("basis_type", "per_100g"))
    basis = "per_serving" if basis_raw in {"per_serving", "per_recipe"} else "per_100g"
    basis_amount = data.get("basis_amount_g") or recipe.serving_weight_g or 100
    values = NutrientValues(
        energy_kcal=nutrition_value(data, "energy_kcal"),
        protein_g=nutrition_value(data, "protein_g"),
        fat_g=nutrition_value(data, "fat_g"),
        carbs_g=nutrition_value(data, "carbs_g"),
        fiber_g=nutrition_value(data, "fiber_g"),
        sodium_mg=nutrition_value(data, "sodium_mg"),
        micronutrients={key: value for key, value in data.get("micronutrients", {}).items()},
    )
    return NutrientReference(
        basis=basis,
        basis_amount_g=float(basis_amount),
        values=values,
        source=str(data.get("source", "recipe-canonical")),
        version=str(data.get("version", "unversioned")),
        confidence=float(data.get("confidence", 0.5)),
    )


def person_nutrition(
    selected: Iterable[CandidateRecipe], person: PersonPlanningProfile, calculator: NutritionCalculator
) -> NutritionReport:
    portions = []
    for recipe in selected:
        actual_g = person.portion_weights_g.get(recipe.recipe_id, recipe.serving_weight_g or 100.0)
        portions.append(
            IngredientPortion(
                ingredient_id=recipe.recipe_id,
                name=recipe.name,
                gross_weight_g=actual_g,
                edible_ratio=1,
                reference=_reference(recipe),
            )
        )
    return calculator.calculate(portions)


def feature_map(recipe: CandidateRecipe) -> dict[str, str]:
    return {
        "protein_kind": recipe.protein_kind,
        "temperature": recipe.temperature,
        "method": recipe.cooking_method or "unknown",
        "food_group": ",".join(sorted(recipe.food_groups)) or "unknown",
    }
