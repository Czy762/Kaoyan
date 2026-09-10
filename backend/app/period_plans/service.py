"""Rolling-window plan construction and future-only safety-aware replanning."""
from __future__ import annotations

import math
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

from ..retrieval.models import CandidateRecipe
from ..safety.models import RecipeCandidate
from ..safety.validator import SafetyEngine
from .models import (
    Checkin,
    CheckinMemoryProposal,
    MealLockStatus,
    NutritionTrendPoint,
    PeriodPlan,
    PeriodPlanRequest,
    PlannedMeal,
    PlanVersion,
    ReplanRequest,
    ReplanResult,
)
from .ports import ConfirmedMemoryWriterPort

HEURISTIC_VERSION = "period-soft-heuristics-v1"


def rolling_windows(duration_days: int) -> list[tuple[int, int]]:
    """Inclusive-exclusive offsets: 3 direct, 7 overlapping 3, 30 overlapping 7."""
    if duration_days == 3:
        return [(0, 3)]
    window, overlap = (3, 1) if duration_days == 7 else (7, 1) if duration_days == 30 else (0, 0)
    if not window:
        raise ValueError("duration_days must be 3, 7, or 30")
    starts = list(range(0, max(1, duration_days - window + 1), window - overlap))
    final_start = duration_days - window
    if starts[-1] != final_start:
        starts.append(final_start)
    return [(start, min(duration_days, start + window)) for start in starts]


def _energy(recipe: CandidateRecipe) -> float | None:
    if not recipe.nutrition:
        return None
    value = recipe.nutrition.get("energy_kcal", recipe.nutrition.get("calories_kcal"))
    return float(value) if isinstance(value, (int, float)) else None


def _safe_view(recipe: CandidateRecipe) -> RecipeCandidate:
    return RecipeCandidate(
        recipe_id=recipe.recipe_id,
        name=recipe.name,
        ingredients=recipe.ingredients,
        allergens=recipe.allergens,
        forbidden_conditions=recipe.forbidden_conditions,
        is_enabled=recipe.is_enabled,
        safety_complete=recipe.safety_complete,
        nutrition=None,
    )


def _planned_time(meal: PlannedMeal) -> datetime:
    hour = {"breakfast": 7, "lunch": 12, "dinner": 18}.get(meal.meal_type.lower(), 12)
    return datetime.combine(meal.day, time(hour=hour), tzinfo=timezone.utc)


class PeriodPlanBuilder:
    """Deterministic rolling builder with cross-day soft penalties."""

    async def build(self, request: PeriodPlanRequest) -> PeriodPlan:
        if not request.candidates:
            raise ValueError("period planning requires candidate recipes")
        candidate_ids = {item.recipe_id for item in request.candidates}
        if len(candidate_ids) != len(request.candidates):
            raise ValueError("candidate recipe_id values must be unique")
        meals: dict[str, PlannedMeal] = {}
        recipe_counts: Counter[str] = Counter()
        method_counts: Counter[str] = Counter()
        group_counts: Counter[str] = Counter()
        daily_energy: dict[date, float] = {}
        for start, end in rolling_windows(request.duration_days):
            for offset in range(start, end):
                day = request.start_date + timedelta(days=offset)
                for meal_type in request.meal_types:
                    slot_id = f"{day.isoformat()}:{meal_type}"
                    if slot_id in meals:
                        continue
                    recipe = max(
                        request.candidates,
                        key=lambda item: (
                            self._score(item, recipe_counts, method_counts, group_counts, daily_energy.get(day)),
                            item.recipe_id,
                        ),
                    )
                    energy = _energy(recipe)
                    meals[slot_id] = PlannedMeal(
                        slot_id=slot_id,
                        day=day,
                        meal_type=meal_type,
                        recipe_id=recipe.recipe_id,
                        portion_weights_g={person_id: recipe.serving_weight_g or 100 for person_id in request.participant_ids},
                        cooking_method=recipe.cooking_method,
                        food_groups=recipe.food_groups,
                        energy_kcal=energy,
                    )
                    recipe_counts[recipe.recipe_id] += 1
                    if recipe.cooking_method:
                        method_counts[recipe.cooking_method] += 1
                    group_counts.update(recipe.food_groups)
                    if energy is not None:
                        daily_energy[day] = daily_energy.get(day, 0) + energy
        ordered = sorted(meals.values(), key=lambda item: (item.day, item.meal_type))
        trends = self._trends(ordered)
        return PeriodPlan(
            plan_id=request.plan_id,
            owner_id=request.owner_id,
            duration_days=request.duration_days,
            start_date=request.start_date,
            meals=ordered,
            versions=[PlanVersion(version=1, reason="initial rolling-window plan",
                                  changed_slot_ids=[item.slot_id for item in ordered],
                                  heuristic_version=HEURISTIC_VERSION)],
            nutrition_trends=trends,
            soft_objective_scores=self._objective_scores(recipe_counts, method_counts, group_counts, daily_energy),
        )

    @staticmethod
    def _score(recipe, recipe_counts, method_counts, group_counts, energy_today):
        energy = _energy(recipe)
        score = recipe.retrieval_score
        score -= recipe_counts[recipe.recipe_id] * 2.5
        if recipe.cooking_method:
            score -= method_counts[recipe.cooking_method] * 0.35
        score -= sum(group_counts[group] for group in recipe.food_groups) * 0.08
        if energy is not None and energy_today is not None:
            score -= abs((energy_today + energy) - 1800) / 1800 * 0.15
        return score

    @staticmethod
    def _trends(meals):
        daily: dict[date, list[float]] = {}
        estimated: dict[date, bool] = {}
        for meal in meals:
            daily.setdefault(meal.day, [])
            if meal.energy_kcal is None:
                estimated[meal.day] = True
            else:
                daily[meal.day].append(meal.energy_kcal)
        return [
            NutritionTrendPoint(
                day=day,
                planned_energy_kcal=sum(values) if values else None,
                estimated=estimated.get(day, False),
            )
            for day, values in sorted(daily.items())
        ]

    @staticmethod
    def _objective_scores(recipe_counts, method_counts, group_counts, daily_energy):
        energies = list(daily_energy.values())
        mean = sum(energies) / len(energies) if energies else 0
        variance = sum((value - mean) ** 2 for value in energies) / len(energies) if energies else 0
        return {
            "recipe_repeat_penalty": -sum(max(0, count - 1) for count in recipe_counts.values()),
            "method_repeat_penalty": -sum(max(0, count - 1) for count in method_counts.values()),
            "food_group_repeat_penalty": -sum(max(0, count - 1) for count in group_counts.values()),
            "daily_energy_variance": variance,
        }


class PeriodReplanner:
    def __init__(self, safety: SafetyEngine | None = None) -> None:
        self._safety = safety or SafetyEngine()

    async def replan(self, request: ReplanRequest) -> ReplanResult:
        plan = request.plan.model_copy(deep=True)
        candidates = {item.recipe_id: item for item in request.candidates}
        validation = self._safety.pre_validate([_safe_view(item) for item in candidates.values()], request.constraints)
        safe_ids = validation.allowed_recipe_ids
        changed: list[str] = []
        blocked: list[str] = []
        failures: list[dict] = []
        prior_counts = Counter(meal.recipe_id for meal in plan.meals)
        for meal in plan.meals:
            current_recipe = candidates.get(meal.recipe_id)
            current_safe = current_recipe is not None and meal.recipe_id in safe_ids
            if meal.lock_status == MealLockStatus.LOCKED and not current_safe:
                meal.lock_status = MealLockStatus.BLOCKED_BY_SAFETY
                meal.lock_reason = "locked meal conflicts with current confirmed hard constraints"
                meal.requires_confirmation = True
                blocked.append(meal.slot_id)
                failures.append({"code": "locked_safety_conflict", "slot_id": meal.slot_id,
                                 "recipe_id": meal.recipe_id, "requires_confirmation": True})
                continue
            affected = meal.slot_id in request.affected_slot_ids or meal.recipe_id in request.affected_recipe_ids
            meal_time = _planned_time(meal)
            if not affected or meal_time <= request.now or meal.lock_status != MealLockStatus.UNLOCKED:
                continue
            replacements = [item for item in request.candidates if item.recipe_id in safe_ids and item.recipe_id != meal.recipe_id]
            if not replacements:
                failures.append({"code": "no_safe_replacement", "slot_id": meal.slot_id})
                continue
            replacement = max(
                replacements,
                key=lambda item: (item.retrieval_score - prior_counts[item.recipe_id] * 2.5, item.recipe_id),
            )
            prior_counts[meal.recipe_id] -= 1
            prior_counts[replacement.recipe_id] += 1
            meal.recipe_id = replacement.recipe_id
            meal.cooking_method = replacement.cooking_method
            meal.food_groups = replacement.food_groups
            meal.energy_kcal = _energy(replacement)
            meal.portion_weights_g = {
                person_id: replacement.serving_weight_g or weight
                for person_id, weight in meal.portion_weights_g.items()
            }
            changed.append(meal.slot_id)
        if changed or blocked:
            old_version = plan.current_version
            plan.current_version += 1
            plan.versions.append(PlanVersion(
                version=plan.current_version,
                parent_version=old_version,
                reason=request.reason,
                changed_slot_ids=changed,
                heuristic_version=HEURISTIC_VERSION,
            ))
            plan.nutrition_trends = PeriodPlanBuilder._trends(plan.meals)
        return ReplanResult(plan=plan, changed_slot_ids=changed, blocked_slot_ids=blocked, failures=failures)


class CheckinService:
    """Creates proposals locally; durable memory is touched only after confirmation."""

    def __init__(self, confirmed_writer: ConfirmedMemoryWriterPort | None = None) -> None:
        self._writer = confirmed_writer

    def add_checkin(self, plan: PeriodPlan, checkin: Checkin) -> tuple[PeriodPlan, CheckinMemoryProposal]:
        updated = plan.model_copy(deep=True)
        updated.checkins.append(checkin)
        matching = next((point for point in updated.nutrition_trends if point.day == checkin.observed_at.date()), None)
        if matching is not None:
            matching.adherence = checkin.adherence
        proposal = CheckinMemoryProposal(
            proposal_id=f"checkin:{checkin.checkin_id}",
            profile_id=checkin.profile_id,
            checkin_id=checkin.checkin_id,
            content=checkin.notes or "period plan check-in",
            structured_value={
                "adherence": checkin.adherence,
                "energy_level": checkin.energy_level,
                "hunger_level": checkin.hunger_level,
                **checkin.structured,
            },
        )
        return updated, proposal

    async def confirm_memory(self, proposal: CheckinMemoryProposal) -> CheckinMemoryProposal:
        if self._writer is None:
            raise RuntimeError("confirmed memory writer is not configured")
        confirmed = proposal.model_copy(update={"status": "confirmed", "requires_user_confirmation": False})
        await self._writer.write_confirmed(confirmed)
        return confirmed
