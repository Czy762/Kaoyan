"""Dependency-injection ports; importing this module opens no connections."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from ..domain.models import Recipe
from ..safety.models import EffectiveConstraints, RecipeCandidate, SafetyValidation
from .models import SearchHit


class DenseSearchPort(Protocol):
    async def search_dense(
        self, *, vector: Sequence[float], limit: int, filter_expression: str
    ) -> Sequence[SearchHit]: ...


class BM25SearchPort(Protocol):
    async def search_bm25(
        self, *, query: str, limit: int, filter_expression: str
    ) -> Sequence[SearchHit]: ...


class EmbeddingPort(Protocol):
    async def embed(self, text: str) -> Sequence[float]: ...


class EmbeddingCachePort(Protocol):
    async def get_vector(self, key: str) -> Sequence[float] | None: ...

    async def set_vector(self, key: str, vector: Sequence[float], ttl_seconds: int) -> None: ...


class EnabledRecipeRepositoryPort(Protocol):
    async def get_enabled(self, recipe_ids: Sequence[str]) -> list[Recipe]: ...


class SafetyValidatorPort(Protocol):
    def pre_validate(
        self,
        recipes: Sequence[RecipeCandidate],
        constraints: EffectiveConstraints,
        *,
        require_nutrition: bool = False,
    ) -> SafetyValidation: ...

    def post_validate(
        self,
        proposed_ids,
        allowlist,
        canonical_recipes: Sequence[RecipeCandidate],
        constraints: EffectiveConstraints,
        *,
        require_nutrition: bool = False,
    ) -> SafetyValidation: ...


class OpenAIEmbeddingsClientPort(Protocol):
    embeddings: Any


class RedisJsonPort(Protocol):
    async def get(self, key: str) -> str | bytes | None: ...

    async def set(self, key: str, value: str, *, ex: int) -> object: ...


class MilvusClientPort(Protocol):
    def search(self, **kwargs: Any) -> Any: ...


ScalarFilterValue = str | int | float | bool
FilterMap = Mapping[str, ScalarFilterValue | Sequence[ScalarFilterValue]]
