"""Asynchronous persistence ports for the canonical domain models."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .models import ConversationState, MealPlan, Profile, Recipe


class RecipeRepository(Protocol):
    async def get(self, recipe_id: str) -> Recipe | None: ...

    async def get_enabled(self, recipe_ids: Sequence[str]) -> list[Recipe]: ...

    async def upsert_many(self, recipes: Sequence[Recipe]) -> int: ...


class ProfileRepository(Protocol):
    async def get_owned(self, profile_id: str, owner_id: str) -> Profile | None: ...

    async def list_owned(self, owner_id: str, page: int, page_size: int) -> tuple[list[Profile], int]: ...


class PlanRepository(Protocol):
    async def get_owned(self, plan_id: str, owner_id: str) -> MealPlan | None: ...

    async def save(self, plan: MealPlan) -> MealPlan: ...


class ConversationRepository(Protocol):
    async def get_owned(self, conversation_id: str, owner_id: str) -> ConversationState | None: ...

    async def save(self, conversation: ConversationState) -> ConversationState: ...
