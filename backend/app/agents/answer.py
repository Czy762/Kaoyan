"""Final language generation constrained to validated turn inputs."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

from ..memory.models import MemorySnapshot
from ..multimodal.client import MultimodalClient
from ..multimodal.models import ChatMessage
from ..safety.models import RecipeCandidate
from ..safety.validator import RecipeAllowlist
from .models import AgentContext, AgentName, AgentResult, DoctorResult, Evidence, NutritionResult, PlanResult
from .specialists import result_for


class AnswerAgent:
    def __init__(self, client: MultimodalClient) -> None:
        self._client = client

    async def stream(
        self,
        context: AgentContext,
        *,
        memory: MemorySnapshot | None,
        evidence: Sequence[Evidence],
        nutrition: NutritionResult | None,
        plan: PlanResult | None,
        doctor: DoctorResult | None,
        safe_recipes: Sequence[RecipeCandidate],
        allowlist: RecipeAllowlist | None,
    ) -> AsyncIterator[str]:
        recipe_ids = plan.recipe_ids if plan is not None else [recipe.recipe_id for recipe in safe_recipes]
        if allowlist is not None:
            recipe_ids = list(allowlist.require_subset(recipe_ids))
        recipes_by_id = {recipe.recipe_id: recipe for recipe in safe_recipes}
        official_recipes = [recipes_by_id[recipe_id].model_dump() for recipe_id in recipe_ids if recipe_id in recipes_by_id]

        recent_changes = []
        if memory is not None:
            recent_changes = [item.model_dump() for item in memory.recent]
        payload: Mapping[str, Any] = {
            "question": context.user_message,
            "effective_profile": context.effective_profile,
            "relevant_recent_changes": recent_changes,
            "evidence": [item.model_dump(exclude={"recipe"}) for item in evidence],
            "nutrition": nutrition.model_dump() if nutrition else None,
            "doctor_dietary_analysis": doctor.model_dump() if doctor else None,
            "candidate_recipe_id_allowlist": sorted(allowlist.recipe_ids) if allowlist else [],
            "official_recipes": official_recipes,
            "plan": plan.model_dump() if plan else None,
        }
        messages = [
            ChatMessage(
                role="system",
                content=(
                    "你是膳食智能问答与表达核心。只能依据用户问题和给定 JSON 上下文回答。"
                    "不得补造档案、近期变化、证据、营养值、菜名、食材或菜谱ID。"
                    "涉及菜谱时只能引用 candidate_recipe_id_allowlist 中且 official_recipes 已提供的ID。"
                    "安全硬约束不可放宽；上下文不足时明确说明并提出最少量确认问题。"
                ),
            ),
            ChatMessage(role="user", content=json.dumps(payload, ensure_ascii=False, default=str)),
        ]
        async for token in self._client.stream_text(messages):
            yield token

    async def run(self, context: AgentContext, **kwargs) -> AgentResult[str]:
        tokens = [token async for token in self.stream(context, **kwargs)]
        return result_for(context, AgentName.ANSWER, "".join(tokens))
