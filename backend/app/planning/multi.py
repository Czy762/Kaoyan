"""Multi-person planning with unioned hard constraints and individual portions."""
from __future__ import annotations

from collections import Counter

from ..nutrition.calculator import NutritionCalculator
from ..safety.validator import RecipeAllowlist, SafetyEngine
from .models import (
    ConstraintKind,
    LedgerEntry,
    MealPlanningResult,
    MultiPlanRequest,
    PlanFailure,
    RecipeSelection,
)
from .optimizer import MenuOptimizer
from .scoring import HEURISTIC_VERSION, candidate_score, feature_map, person_nutrition
from .single import safety_view


class MultiPersonPlanner:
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

    async def plan(self, request: MultiPlanRequest) -> MealPlanningResult:
        constraints = self._safety.union_constraints([person.safety for person in request.participants])
        if not constraints.complete:
            return self._failed(
                "constraints_incomplete",
                "At least one participant has unknown or unconfirmed hard constraints",
                {"participants": list(constraints.participant_ids)},
            )
        validation = self._safety.pre_validate([safety_view(item) for item in request.candidates], constraints)
        safe_ids = validation.allowed_recipe_ids
        safe = [item for item in request.candidates if item.recipe_id in safe_ids]
        if len(safe) < request.recipe_count:
            return self._failed(
                "no_feasible_safe_menu",
                "Unioned allergy/medical constraints leave too few enabled recipes",
                {
                    "required": request.recipe_count,
                    "available": len(safe),
                    "rejected_recipe_ids": validation.rejected_recipe_ids,
                    "issue_codes": sorted({issue.code for issue in validation.issues}),
                },
            )
        scores = {item.recipe_id: candidate_score(item, request.participants) for item in safe}
        features = {item.recipe_id: feature_map(item) for item in safe}
        selected_ids, optimizer_name = self._optimizer.select(
            scores=scores, features=features, count=request.recipe_count
        )
        canonical = {item.recipe_id: item for item in safe}
        post = self._safety.post_validate(
            selected_ids,
            RecipeAllowlist(safe_ids),
            [safety_view(item) for item in safe],
            constraints,
        )
        selected = [canonical[recipe_id] for recipe_id in selected_ids if recipe_id in post.allowed_recipe_ids]
        if len(selected) != request.recipe_count:
            return self._failed(
                "post_validation_failed", "The selected menu failed the final hard safety gate", {}
            )
        per_person = {
            person.person_id: person_nutrition(selected, person, self._nutrition)
            for person in request.participants
        }
        ledger = [
            LedgerEntry(
                constraint="union of every participant allergy and medical restriction",
                kind=ConstraintKind.HARD,
                satisfied=True,
                details=f"all {len(selected)} recipes passed pre/post validation",
            ),
            *self._balance_ledger(selected, request),
        ]
        return MealPlanningResult(
            feasible=True,
            selections=[
                RecipeSelection(
                    recipe_id=item.recipe_id,
                    portions_g={
                        person.person_id: person.portion_weights_g.get(
                            item.recipe_id, item.serving_weight_g or 100
                        )
                        for person in request.participants
                    },
                    score=scores[item.recipe_id],
                )
                for item in selected
            ],
            per_person_nutrition=per_person,
            constraint_ledger=ledger,
            optimizer=optimizer_name,
            heuristic_version=HEURISTIC_VERSION,
        )

    def _failed(self, code, message, details):
        return MealPlanningResult(
            feasible=False,
            failures=[PlanFailure(code=code, message=message, details=details)],
            constraint_ledger=[LedgerEntry(
                constraint="union of every participant allergy and medical restriction",
                kind=ConstraintKind.HARD,
                satisfied=False,
                details=message,
            )],
            optimizer="none",
            heuristic_version=HEURISTIC_VERSION,
        )

    @staticmethod
    def _balance_ledger(selected, request):
        def diversity(name, values):
            known = [value for value in values if value and value != "unknown"]
            return LedgerEntry(
                constraint=name,
                kind=ConstraintKind.SOFT,
                satisfied=len(set(known)) >= min(2, len(known)) if known else False,
                score=len(set(known)),
                details="versioned household menu heuristic, not a medical standard",
                heuristic_version=HEURISTIC_VERSION,
            )

        food_groups = [group for item in selected for group in item.food_groups]
        preference_hits = sum(
            bool(set(item.tags) & set(person.preferred_terms))
            for person in request.participants for item in selected
        )
        repeats = sum(
            item.recipe_id in person.recent_recipe_ids
            for person in request.participants for item in selected
        )
        return [
            diversity("meat/vegetarian balance", [item.protein_kind for item in selected]),
            diversity("hot/cold balance", [item.temperature for item in selected]),
            diversity("cooking method diversity", [item.cooking_method for item in selected]),
            diversity("food-group diversity", food_groups),
            LedgerEntry(constraint="household preference coverage", kind=ConstraintKind.SOFT,
                        satisfied=preference_hits > 0 or not any(p.preferred_terms for p in request.participants),
                        score=preference_hits, details="versioned preference heuristic",
                        heuristic_version=HEURISTIC_VERSION),
            LedgerEntry(constraint="recent repetition", kind=ConstraintKind.SOFT,
                        satisfied=repeats == 0, score=-repeats,
                        details="versioned repetition heuristic", heuristic_version=HEURISTIC_VERSION),
        ]
