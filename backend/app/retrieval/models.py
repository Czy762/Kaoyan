"""Typed contracts for hybrid retrieval and deterministic reranking."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..safety.models import EffectiveConstraints


class RetrievalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RetrievalRequest(RetrievalModel):
    query: str = Field(min_length=1)
    intent: str = "recipe_search"
    constraints: EffectiveConstraints
    nutrition_targets: dict[str, float] = Field(default_factory=dict)
    recent_recipe_ids: frozenset[str] = frozenset()
    recent_change_terms: frozenset[str] = frozenset()
    stable_preference_terms: frozenset[str] = frozenset()
    preferred_methods: frozenset[str] = frozenset()
    limit: int = Field(default=20, ge=1, le=60)


class SearchHit(RetrievalModel):
    recipe_id: str = Field(min_length=1)
    score: float
    source: Literal["dense", "bm25"]
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScoreComponent(RetrievalModel):
    name: Literal[
        "rrf",
        "query_intent",
        "nutrition_fit",
        "recent_change",
        "stable_preference",
        "diversity",
    ]
    raw: float
    weight: float
    weighted: float
    reason: str


class CandidateRecipe(RetrievalModel):
    """Canonical enabled Mongo recipe enriched only with retrieval metadata."""

    recipe_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    ingredients: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
    forbidden_conditions: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    cuisine: str = ""
    category: str = ""
    nutrition: dict[str, Any] | None = None
    is_enabled: Literal[True] = True
    safety_complete: bool = True
    prep_time_minutes: int | None = Field(default=None, ge=0)
    cooking_method: str = ""
    serving_weight_g: float | None = Field(default=None, gt=0)
    food_groups: frozenset[str] = frozenset()
    temperature: Literal["hot", "cold", "ambient", "unknown"] = "unknown"
    protein_kind: Literal["meat", "vegetarian", "unknown"] = "unknown"
    retrieval_score: float = 0
    score_components: list[ScoreComponent] = Field(default_factory=list)
    retrieval_sources: frozenset[Literal["dense", "bm25"]] = frozenset()
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievalDiagnostics(RetrievalModel):
    dense_available: bool
    bm25_available: bool
    canonical_ids_loaded: int = Field(ge=0)
    rejected_ids: list[str] = Field(default_factory=list)
