"""Deterministic pre/post recommendation safety gates."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from .models import (
    ConstraintStatus,
    EffectiveConstraints,
    RecipeCandidate,
    SafetyConstraint,
    SafetyIssue,
    SafetyValidation,
)
from .normalization import IngredientNormalizer


class SafetyValidationError(ValueError):
    """Raised when a caller attempts to bypass a hard constraint."""


class RecipeAllowlist:
    """Immutable candidate-ID gate used at every model boundary."""

    def __init__(self, recipe_ids: Iterable[str]) -> None:
        ids = frozenset(recipe_id.strip() for recipe_id in recipe_ids if recipe_id and recipe_id.strip())
        if not ids:
            raise SafetyValidationError("候选菜谱白名单为空")
        self._ids = ids

    @property
    def recipe_ids(self) -> frozenset[str]:
        return self._ids

    def require_subset(self, proposed_ids: Iterable[str]) -> tuple[str, ...]:
        proposed = tuple(dict.fromkeys(proposed_ids))
        illegal = sorted(set(proposed) - self._ids)
        if illegal:
            raise SafetyValidationError(f"模型返回了白名单外的菜谱 ID: {', '.join(illegal)}")
        return proposed


class SafetyEngine:
    """Combines participant hard constraints and validates recipe candidates."""

    def __init__(self, normalizer: IngredientNormalizer | None = None) -> None:
        self.normalizer = normalizer or IngredientNormalizer()

    def union_constraints(self, constraints: Sequence[SafetyConstraint]) -> EffectiveConstraints:
        if not constraints:
            return EffectiveConstraints(complete=False)
        complete = all(item.status == ConstraintStatus.CONFIRMED for item in constraints)
        return EffectiveConstraints(
            participant_ids=tuple(item.subject_id for item in constraints),
            allergens=frozenset().union(*(self.normalizer.expand_allergens(item.allergens) for item in constraints)),
            forbidden_ingredients=frozenset().union(
                *(self.normalizer.normalize_many(item.forbidden_ingredients) for item in constraints)
            ),
            forbidden_conditions=frozenset().union(
                *(frozenset(condition.strip().lower() for condition in item.forbidden_conditions) for item in constraints)
            ),
            disabled_recipe_ids=frozenset().union(*(item.disabled_recipe_ids for item in constraints)),
            complete=complete,
        )

    def pre_validate(
        self,
        recipes: Sequence[RecipeCandidate],
        constraints: EffectiveConstraints,
        *,
        require_nutrition: bool = False,
    ) -> SafetyValidation:
        accepted: list[RecipeCandidate] = []
        rejected: list[str] = []
        issues: list[SafetyIssue] = []
        if not constraints.complete:
            issues.append(SafetyIssue(code="constraints_incomplete", message="参与者约束未知或未确认，已按失败关闭处理"))
            return SafetyValidation(rejected_recipe_ids=[r.recipe_id for r in recipes], issues=issues)

        for recipe in recipes:
            issue = self._recipe_issue(recipe, constraints, require_nutrition=require_nutrition)
            if issue is None:
                accepted.append(recipe)
            else:
                rejected.append(recipe.recipe_id)
                issues.append(issue)
        return SafetyValidation(accepted=accepted, rejected_recipe_ids=rejected, issues=issues)

    def post_validate(
        self,
        proposed_ids: Iterable[str],
        allowlist: RecipeAllowlist,
        canonical_recipes: Sequence[RecipeCandidate],
        constraints: EffectiveConstraints,
        *,
        require_nutrition: bool = False,
    ) -> SafetyValidation:
        ids = allowlist.require_subset(proposed_ids)
        canonical = {recipe.recipe_id: recipe for recipe in canonical_recipes}
        missing = [recipe_id for recipe_id in ids if recipe_id not in canonical]
        if missing:
            raise SafetyValidationError(f"菜谱正式数据缺失: {', '.join(missing)}")
        return self.pre_validate(
            [canonical[recipe_id] for recipe_id in ids],
            constraints,
            require_nutrition=require_nutrition,
        )

    def _recipe_issue(
        self,
        recipe: RecipeCandidate,
        constraints: EffectiveConstraints,
        *,
        require_nutrition: bool,
    ) -> SafetyIssue | None:
        if recipe.is_enabled is not True:
            return SafetyIssue(code="recipe_unavailable", message="菜谱不存在、禁用或状态未知", recipe_id=recipe.recipe_id)
        if not recipe.safety_complete:
            return SafetyIssue(code="recipe_safety_unknown", message="菜谱安全字段不完整", recipe_id=recipe.recipe_id)
        if recipe.recipe_id in constraints.disabled_recipe_ids:
            return SafetyIssue(code="recipe_disabled", message="菜谱已被硬约束禁用", recipe_id=recipe.recipe_id)
        if require_nutrition and not recipe.nutrition:
            return SafetyIssue(code="nutrition_unknown", message="精确计算所需营养数据缺失", recipe_id=recipe.recipe_id)

        ingredients = self.normalizer.ingredient_entities(recipe.ingredients)
        recipe_allergens = self.normalizer.expand_allergens(recipe.allergens)
        if ingredients & constraints.forbidden_ingredients:
            return SafetyIssue(code="forbidden_ingredient", message="菜谱命中明确禁忌食材", recipe_id=recipe.recipe_id)
        if (ingredients | recipe_allergens) & constraints.allergens:
            return SafetyIssue(code="allergen", message="菜谱命中过敏原家族", recipe_id=recipe.recipe_id)
        conditions = {condition.strip().lower() for condition in recipe.forbidden_conditions}
        if conditions & constraints.forbidden_conditions:
            return SafetyIssue(code="medical_constraint", message="菜谱与已确认医疗饮食限制冲突", recipe_id=recipe.recipe_id)
        return None
