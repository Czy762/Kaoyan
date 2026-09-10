"""Planning protocols for route/agent dependency injection."""
from __future__ import annotations

from typing import Protocol

from .models import MealPlanningResult, MultiPlanRequest, SinglePlanRequest


class SinglePersonPlannerPort(Protocol):
    async def plan(self, request: SinglePlanRequest) -> MealPlanningResult: ...


class MultiPersonPlannerPort(Protocol):
    async def plan(self, request: MultiPlanRequest) -> MealPlanningResult: ...


class MenuOptimizerPort(Protocol):
    def select(self, *, scores: dict[str, float], features: dict[str, dict[str, str]], count: int) -> tuple[list[str], str]: ...
