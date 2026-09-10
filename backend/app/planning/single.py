"""Single-person planner using only prevalidated retrieval candidates."""
from __future__ import annotations

from ..nutrition.calculator import NutritionCalculator
from ..retrieval.models import CandidateRecipe
from ..safety.models import RecipeCandidate
from ..safety.validator import RecipeAllowlist, SafetyEngine
from .models import (
    ConstraintKind,
    LedgerEntry,
    MealPlanningResult,
    PlanFailure,
    RecipeSelection,
    SinglePlanRequest,
)
from .optimizer import MenuOptimizer
from .scoring import HEURISTIC_VERSION, candidate_score, feature_map, person_nutrition


def safety_view(recipe: CandidateRecipe) -> RecipeCandidate:
    numeric_nutrition = None
    if recipe.nutrition:
        numeric_nutrition = {
            key: float(value) for key, value in recipe.nutrition.items() if isinstance(value, (int, float))
        }
    return RecipeCandidate(
        recipe_id=recipe.recipe_id,
        name=recipe.name,
        ingredients=recipe.ingredients,
        allergens=recipe.allergens,
        forbidden_conditions=recipe.forbidden_conditions,
        is_enabled=recipe.is_enabled,
        safety_complete=recipe.safety_complete,
        nutrition=numeric_nutrition,
    )


class SinglePersonPlanner:
    def __init__(
        self,
        *,
        safety: SafetyEngine | None = None,
        optimizer: MenuOptimizer | None = None,
        nutrition: NutritionCalculator | None = None,
    ) -> None:
        self._safety = safety or SafetyEngine()
        self._optimizer = optimizer or MenuOptimizer()
        self._nutrition = nutrition or NutritionCalculator()

    async def plan(self, request: SinglePlanRequest) -> MealPlanningResult:
        constraints = self._safety.union_constraints([request.participant.safety])
        validation = self._safety.pre_validate([safety_view(item) for item in request.candidates], constraints)
        safe_ids = validation.allowed_recipe_ids
        safe = [item for item in request.candidates if item.recipe_id in safe_ids]
        hard_ledger = LedgerEntry(
            constraint="confirmed allergy and medical restrictions",
            kind=ConstraintKind.HARD,
            satisfied=constraints.complete,
            details=(
                f"{len(safe)} of {len(request.candidates)} candidates passed; "
                "only passing candidates remain eligible"
            ),
        )
        if not constraints.complete:
            return self._failure("constraints_incomplete", "Participant hard constraints are not confirmed", hard_ledger)
        if len(safe) < request.recipe_count:
            return MealPlanningResult(
                feasible=False,
                constraint_ledger=[hard_ledger],
                failures=[PlanFailure(
                    code="insufficient_safe_candidates",
                    message="Not enough safe enabled candidates to build the requested menu",
                    details={"required": request.recipe_count, "available": len(safe)},
                )],
                optimizer="none",
                heuristic_version=HEURISTIC_VERSION,
            )
        scores = {item.recipe_id: candidate_score(item, [request.participant]) for item in safe}
        ids, optimizer_name = self._optimizer.select(
            scores=scores,
            features={item.recipe_id: feature_map(item) for item in safe},
            count=request.recipe_count,
        )
        canonical = {item.recipe_id: item for item in safe}
        post = self._safety.post_validate(
            ids,
            RecipeAllowlist(safe_ids),
            [safety_view(item) for item in safe],
            constraints,
        )
        selected = [canonical[recipe_id] for recipe_id in ids if recipe_id in post.allowed_recipe_ids]
        if len(selected) != request.recipe_count:
            return self._failure("post_validation_failed", "Selected menu failed the final hard safety gate", hard_ledger)
        person = request.participant
        nutrition = person_nutrition(selected, person, self._nutrition)
        ledger = [hard_ledger, *self._soft_ledger(selected, person, nutrition)]
        return MealPlanningResult(
            feasible=True,
            selections=[
                RecipeSelection(
                    recipe_id=item.recipe_id,
                    portions_g={person.person_id: person.portion_weights_g.get(item.recipe_id, item.serving_weight_g or 100)},
                    score=scores[item.recipe_id],
                )
                for item in selected
            ],
            per_person_nutrition={person.person_id: nutrition},
            constraint_ledger=ledger,
            optimizer=optimizer_name,
            heuristic_version=HEURISTIC_VERSION,
        )

    def _failure(self, code, message, ledger):
        return MealPlanningResult(
            feasible=False,
            constraint_ledger=[ledger],
            failures=[PlanFailure(code=code, message=message)],
            optimizer="none",
            heuristic_version=HEURISTIC_VERSION,
        )

    @staticmethod
    def _soft_ledger(selected, person, nutrition):
        methods = [item.cooking_method for item in selected if item.cooking_method]
        prep_ok = all(
            person.max_prep_minutes is None
            or item.prep_time_minutes is None
            or item.prep_time_minutes <= person.max_prep_minutes
            for item in selected
        )
        repeat_count = sum(item.recipe_id in person.recent_recipe_ids for item in selected)
        preference_hits = sum(bool(set(item.tags) & set(person.preferred_terms)) for item in selected)
        ledger = [
            LedgerEntry(constraint="preparation time", kind=ConstraintKind.SOFT, satisfied=prep_ok,
                        details="soft convenience target", heuristic_version=HEURISTIC_VERSION),
            LedgerEntry(constraint="cooking method diversity", kind=ConstraintKind.SOFT,
                        satisfied=len(methods) == len(set(methods)), score=len(set(methods)),
                        details="versioned menu heuristic, not a medical standard", heuristic_version=HEURISTIC_VERSION),
            LedgerEntry(constraint="recent recipe repetition", kind=ConstraintKind.SOFT,
                        satisfied=repeat_count == 0, score=-repeat_count, heuristic_version=HEURISTIC_VERSION),
            LedgerEntry(constraint="stable preferences", kind=ConstraintKind.SOFT,
                        satisfied=preference_hits > 0 or not person.preferred_terms, score=preference_hits,
                        heuristic_version=HEURISTIC_VERSION),
        ]
        for nutrient, target in person.nutrition_targets.items():
            actual = getattr(nutrition.values, nutrient, None)
            deviation = abs(actual - target.target) / target.target if actual is not None and target.target else None
            ledger.append(LedgerEntry(
                constraint=f"nutrition target: {nutrient}", kind=ConstraintKind.SOFT,
                satisfied=deviation is not None and deviation <= 0.15,
                score=0 if deviation is None else -deviation * target.importance,
                details="unknown when source nutrition is missing" if deviation is None else f"relative deviation {deviation:.3f}",
                heuristic_version=HEURISTIC_VERSION,
            ))
        return ledger
