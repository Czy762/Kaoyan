"""Thin async Milvus adapters for dense and built-in BM25 search."""
from __future__ import annotations

import asyncio
import inspect
from collections.abc import Sequence
from typing import Any

from .models import SearchHit


async def _invoke(method, **kwargs):
    if inspect.iscoroutinefunction(method):
        return await method(**kwargs)
    return await asyncio.to_thread(method, **kwargs)


def _hits(raw: Any, source: str) -> list[SearchHit]:
    rows = raw[0] if raw and isinstance(raw, list) and raw and isinstance(raw[0], list) else (raw or [])
    result: list[SearchHit] = []
    for row in rows:
        entity = row.get("entity", {}) if isinstance(row, dict) else getattr(row, "entity", {})
        recipe_id = entity.get("recipe_id") if isinstance(entity, dict) else getattr(entity, "recipe_id", None)
        recipe_id = recipe_id or (row.get("id") if isinstance(row, dict) else getattr(row, "id", None))
        score = row.get("distance", row.get("score", 0)) if isinstance(row, dict) else getattr(row, "distance", 0)
        if recipe_id:
            result.append(SearchHit(recipe_id=str(recipe_id), score=float(score), source=source, metadata=dict(entity)))
    return result


class MilvusHybridSearchAdapter:
    def __init__(self, client: Any, *, collection_name: str) -> None:
        self._client = client
        self._collection = collection_name

    async def search_dense(
        self, *, vector: Sequence[float], limit: int, filter_expression: str
    ) -> Sequence[SearchHit]:
        raw = await _invoke(
            self._client.search,
            collection_name=self._collection,
            data=[list(vector)],
            anns_field="dense_vector",
            limit=limit,
            filter=filter_expression,
            output_fields=["recipe_id"],
            search_params={"metric_type": "COSINE"},
        )
        return _hits(raw, "dense")

    async def search_bm25(
        self, *, query: str, limit: int, filter_expression: str
    ) -> Sequence[SearchHit]:
        raw = await _invoke(
            self._client.search,
            collection_name=self._collection,
            data=[query],
            anns_field="sparse_vector",
            limit=limit,
            filter=filter_expression,
            output_fields=["recipe_id"],
            search_params={"metric_type": "BM25"},
        )
        return _hits(raw, "bm25")
