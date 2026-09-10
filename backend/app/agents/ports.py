"""Injected asynchronous ports used by specialist agents."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

from ..safety.models import RecipeCandidate
from .models import AgentContext, Evidence, NutritionResult, PlanResult


class RetrievalPort(Protocol):
    async def retrieve(
        self,
        *,
        query: str,
        effective_profile: dict[str, Any],
        limit: int,
    ) -> list[Evidence]: ...


class NutritionPort(Protocol):
    async def analyze(
        self,
        *,
        effective_profile: dict[str, Any],
        recipes: Sequence[RecipeCandidate],
        participant_ids: Sequence[str],
        precise: bool,
    ) -> NutritionResult: ...


class PlannerPort(Protocol):
    async def plan(
        self,
        *,
        context: AgentContext,
        recipes: Sequence[RecipeCandidate],
        nutrition: NutritionResult | None,
    ) -> PlanResult: ...
