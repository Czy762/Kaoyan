"""Fail-closed hybrid retrieval with RRF and explainable feature reranking."""
from __future__ import annotations

import asyncio
import math
import re
from collections import defaultdict
from collections.abc import Sequence

from ..domain.models import Recipe
from ..safety.models import RecipeCandidate
from ..safety.validator import RecipeAllowlist
from .models import CandidateRecipe, RetrievalDiagnostics, RetrievalRequest, ScoreComponent, SearchHit
from .ports import BM25SearchPort, DenseSearchPort, EmbeddingPort, EnabledRecipeRepositoryPort, SafetyValidatorPort
from .schema import build_hard_filter

_TOKEN = re.compile(r"[\w\u3400-\u9fff]+", re.UNICODE)


def _tokens(value: str) -> set[str]:
    return {token.lower() for token in _TOKEN.findall(value) if token.strip()}


def _closeness(actual: float, target: float) -> float:
    if target <= 0:
        return 0
    return max(-1.0, 1.0 - abs(actual - target) / target)


def _numeric(nutrition: dict, key: str) -> float | None:
    aliases = {
        "energy_kcal": ("energy_kcal", "calories_kcal"),
        "carbs_g": ("carbs_g", "carbohydrate_g"),
    }
    for candidate in aliases.get(key, (key,)):
        value = nutrition.get(candidate)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def reciprocal_rank_fusion(
    dense: Sequence[SearchHit], bm25: Sequence[SearchHit], *, k: int = 60
) -> tuple[dict[str, float], dict[str, frozenset[str]]]:
    scores: dict[str, float] = defaultdict(float)
    sources: dict[str, set[str]] = defaultdict(set)
    for hits in (dense, bm25):
        seen: set[str] = set()
        for rank, hit in enumerate(hits, start=1):
            if hit.recipe_id in seen:
                continue
            seen.add(hit.recipe_id)
            scores[hit.recipe_id] += 1.0 / (k + rank)
            sources[hit.recipe_id].add(hit.source)
    return dict(scores), {key: frozenset(value) for key, value in sources.items()}


class FeatureReranker:
    """Pure feature scorer: it never calls a generative model."""

    VERSION = "feature-rerank-v1"
    WEIGHTS = {
        "rrf": 4.0,
        "query_intent": 1.5,
        "nutrition_fit": 1.0,
        "recent_change": 1.2,
        "stable_preference": 1.0,
        "diversity": 0.8,
    }

    def rerank(
        self,
        recipes: Sequence[Recipe],
        request: RetrievalRequest,
        rrf_scores: dict[str, float],
        sources: dict[str, frozenset[str]],
    ) -> list[CandidateRecipe]:
        query_terms = _tokens(f"{request.query} {request.intent}")
        selected_methods: dict[str, int] = defaultdict(int)
        selected_groups: dict[str, int] = defaultdict(int)
        remaining = list(recipes)
        output: list[CandidateRecipe] = []
        while remaining:
            scored = [
                self._score(recipe, request, query_terms, rrf_scores, selected_methods, selected_groups)
                for recipe in remaining
            ]
            chosen, components, total = max(scored, key=lambda item: (item[2], item[0].recipe_id))
            candidate = self._candidate(chosen, total, components, sources.get(chosen.recipe_id, frozenset()))
            output.append(candidate)
            method = candidate.cooking_method.lower()
            if method:
                selected_methods[method] += 1
            for group in candidate.food_groups:
                selected_groups[group] += 1
            remaining = [recipe for recipe in remaining if recipe.recipe_id != chosen.recipe_id]
        return output

    def _score(self, recipe, request, query_terms, rrf_scores, selected_methods, selected_groups):
        searchable = _tokens(" ".join([recipe.name, recipe.cuisine, recipe.category, *recipe.tags, *recipe.ingredients]))
        intent_raw = len(query_terms & searchable) / max(1, len(query_terms))
        nutrition = recipe.nutrition.model_dump()
        fits = [
            _closeness(actual, target)
            for key, target in request.nutrition_targets.items()
            if (actual := _numeric(nutrition, key)) is not None
        ]
        nutrition_raw = sum(fits) / len(fits) if fits else 0.0
        recent_change_raw = len(searchable & set(request.recent_change_terms)) / max(1, len(request.recent_change_terms))
        preference_raw = len(searchable & set(request.stable_preference_terms)) / max(
            1, len(request.stable_preference_terms)
        )
        method = next((tag.split(":", 1)[1] for tag in recipe.tags if tag.startswith("method:")), "")
        groups = {tag.split(":", 1)[1] for tag in recipe.tags if tag.startswith("food_group:")}
        diversity_raw = -1.0 if recipe.recipe_id in request.recent_recipe_ids else 0.0
        if method:
            diversity_raw -= min(1.0, selected_methods[method] * 0.35)
        if groups:
            diversity_raw -= min(0.5, sum(selected_groups[group] for group in groups) * 0.1)
        if method and method in request.preferred_methods:
            preference_raw += 0.25

        raw_values = {
            "rrf": rrf_scores.get(recipe.recipe_id, 0.0),
            "query_intent": intent_raw,
            "nutrition_fit": nutrition_raw,
            "recent_change": recent_change_raw,
            "stable_preference": preference_raw,
            "diversity": diversity_raw,
        }
        components = [
            ScoreComponent(
                name=name,
                raw=raw,
                weight=self.WEIGHTS[name],
                weighted=raw * self.WEIGHTS[name],
                reason=self._reason(name, raw),
            )
            for name, raw in raw_values.items()
        ]
        return recipe, components, sum(component.weighted for component in components)

    @staticmethod
    def _reason(name: str, raw: float) -> str:
        labels = {
            "rrf": "dense/BM25 reciprocal rank contribution",
            "query_intent": "query and recipe term alignment",
            "nutrition_fit": "distance from requested nutrition targets",
            "recent_change": "alignment with recent confirmed changes",
            "stable_preference": "alignment with confirmed stable preferences",
            "diversity": "recent repetition and current-list diversity penalty",
        }
        return f"{labels[name]} ({raw:.4f})"

    def _candidate(self, recipe, score, components, sources) -> CandidateRecipe:
        method = next((tag.split(":", 1)[1] for tag in recipe.tags if tag.startswith("method:")), "")
        food_groups = frozenset(
            tag.split(":", 1)[1] for tag in recipe.tags if tag.startswith("food_group:")
        )
        temperature = next((tag.split(":", 1)[1] for tag in recipe.tags if tag.startswith("temperature:")), "unknown")
        protein_kind = next((tag.split(":", 1)[1] for tag in recipe.tags if tag.startswith("protein_kind:")), "unknown")
        return CandidateRecipe(
            recipe_id=recipe.recipe_id,
            name=recipe.name,
            ingredients=recipe.ingredients,
            allergens=recipe.allergens,
            forbidden_conditions=recipe.forbidden_conditions,
            tags=recipe.tags,
            cuisine=recipe.cuisine,
            category=recipe.category,
            nutrition=recipe.nutrition.model_dump(),
            prep_time_minutes=None,
            cooking_method=method,
            serving_weight_g=recipe.nutrition.basis_amount_g,
            food_groups=food_groups,
            temperature=temperature if temperature in {"hot", "cold", "ambient"} else "unknown",
            protein_kind=protein_kind if protein_kind in {"meat", "vegetarian"} else "unknown",
            retrieval_score=score,
            score_components=components,
            retrieval_sources=sources,
            metadata={"reranker_version": self.VERSION},
        )


class HybridRecipeRetriever:
    """Concurrent dense/BM25 retrieval with canonical-Mongo and safety gates."""

    BRANCH_TOP_K = 60

    def __init__(
        self,
        *,
        dense: DenseSearchPort,
        bm25: BM25SearchPort,
        embeddings: EmbeddingPort,
        recipes: EnabledRecipeRepositoryPort,
        safety: SafetyValidatorPort,
        reranker: FeatureReranker | None = None,
    ) -> None:
        self._dense = dense
        self._bm25 = bm25
        self._embeddings = embeddings
        self._recipes = recipes
        self._safety = safety
        self._reranker = reranker or FeatureReranker()
        self.last_diagnostics: RetrievalDiagnostics | None = None

    async def retrieve(self, request: RetrievalRequest) -> list[CandidateRecipe]:
        filter_expression = build_hard_filter(request.constraints)

        async def dense_branch():
            vector = await self._embeddings.embed(request.query)
            return await self._dense.search_dense(
                vector=vector, limit=self.BRANCH_TOP_K, filter_expression=filter_expression
            )

        dense_result, bm25_result = await asyncio.gather(
            dense_branch(),
            self._bm25.search_bm25(
                query=request.query, limit=self.BRANCH_TOP_K, filter_expression=filter_expression
            ),
            return_exceptions=True,
        )
        dense_ok = not isinstance(dense_result, BaseException)
        bm25_ok = not isinstance(bm25_result, BaseException)
        dense_hits = list(dense_result) if dense_ok else []
        bm25_hits = list(bm25_result) if bm25_ok else []
        if not dense_hits and not bm25_hits:
            self.last_diagnostics = RetrievalDiagnostics(dense_available=dense_ok, bm25_available=bm25_ok)
            return []

        rrf, sources = reciprocal_rank_fusion(dense_hits, bm25_hits, k=60)
        ordered_ids = sorted(rrf, key=lambda recipe_id: (-rrf[recipe_id], recipe_id))
        canonical = await self._recipes.get_enabled(ordered_ids)
        canonical_map = {recipe.recipe_id: recipe for recipe in canonical if recipe.is_enabled}
        ordered_recipes = [canonical_map[recipe_id] for recipe_id in ordered_ids if recipe_id in canonical_map]
        safety_candidates = [
            RecipeCandidate(
                recipe_id=recipe.recipe_id,
                name=recipe.name,
                ingredients=recipe.ingredients,
                allergens=recipe.allergens,
                forbidden_conditions=recipe.forbidden_conditions,
                is_enabled=True,
                safety_complete=True,
                nutrition=recipe.nutrition.model_dump(),
            )
            for recipe in ordered_recipes
        ]
        pre = self._safety.pre_validate(safety_candidates, request.constraints)
        accepted_ids = pre.allowed_recipe_ids
        safe_recipes = [recipe for recipe in ordered_recipes if recipe.recipe_id in accepted_ids]
        ranked = self._reranker.rerank(safe_recipes, request, rrf, sources)[: request.limit]
        if ranked:
            allowlist = RecipeAllowlist(accepted_ids)
            post = self._safety.post_validate(
                [item.recipe_id for item in ranked], allowlist, safety_candidates, request.constraints
            )
            post_ids = post.allowed_recipe_ids
            ranked = [item for item in ranked if item.recipe_id in post_ids]
        self.last_diagnostics = RetrievalDiagnostics(
            dense_available=dense_ok,
            bm25_available=bm25_ok,
            canonical_ids_loaded=len(canonical_map),
            rejected_ids=pre.rejected_recipe_ids,
        )
        return ranked
