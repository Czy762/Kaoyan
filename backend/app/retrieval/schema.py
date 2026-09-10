"""Milvus recipe schema and safe hard-constraint filter generation."""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from ..safety.models import EffectiveConstraints


CHINESE_ANALYZER: dict[str, Any] = {
    "type": "chinese",
    "tokenizer": "jieba",
    "filter": ["cnalphanumonly", "lowercase"],
    "description": "Jieba segmentation with CJK/alphanumeric normalization for recipe BM25 fields.",
}


def recipe_collection_schema(*, dense_dimension: int, index_version: str) -> dict[str, Any]:
    """Return an SDK-neutral schema that a composition root can map to pymilvus."""
    if dense_dimension <= 0:
        raise ValueError("dense_dimension must be positive")
    return {
        "description": f"Enabled canonical recipes; hybrid index {index_version}",
        "enable_dynamic_field": False,
        "fields": [
            {"name": "recipe_id", "type": "VARCHAR", "max_length": 128, "primary": True},
            {"name": "enabled", "type": "BOOL"},
            {"name": "name", "type": "VARCHAR", "max_length": 512},
            {"name": "search_text", "type": "VARCHAR", "max_length": 16384, "enable_analyzer": True,
             "enable_match": True, "analyzer_params": CHINESE_ANALYZER},
            {"name": "dense_vector", "type": "FLOAT_VECTOR", "dim": dense_dimension},
            {"name": "sparse_vector", "type": "SPARSE_FLOAT_VECTOR"},
            {"name": "allergens", "type": "ARRAY", "element_type": "VARCHAR", "max_capacity": 128,
             "max_length": 128},
            {"name": "ingredients_normalized", "type": "ARRAY", "element_type": "VARCHAR",
             "max_capacity": 512, "max_length": 128},
            {"name": "forbidden_conditions", "type": "ARRAY", "element_type": "VARCHAR",
             "max_capacity": 128, "max_length": 128},
        ],
        "functions": [{"name": "recipe_bm25", "type": "BM25", "input": ["search_text"],
                       "output": ["sparse_vector"]}],
    }


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _not_contains_any(field: str, values: Sequence[str]) -> str | None:
    clean = sorted({value.strip().lower() for value in values if value and value.strip()})
    if not clean:
        return None
    return " and ".join(f"not array_contains({field}, {_quote(value)})" for value in clean)


def build_hard_filter(
    constraints: EffectiveConstraints,
    *,
    extra_equalities: Mapping[str, str | int | float | bool] | None = None,
) -> str:
    """Build a filter applied to both retrieval branches before top-k selection."""
    clauses = ["enabled == true"]
    for field, values in (
        ("allergens", constraints.allergens),
        ("ingredients_normalized", constraints.forbidden_ingredients),
        ("forbidden_conditions", constraints.forbidden_conditions),
    ):
        clause = _not_contains_any(field, tuple(values))
        if clause:
            clauses.append(clause)
    if constraints.disabled_recipe_ids:
        ids = ", ".join(_quote(item) for item in sorted(constraints.disabled_recipe_ids))
        clauses.append(f"recipe_id not in [{ids}]")
    for field, value in sorted((extra_equalities or {}).items()):
        if not field.replace("_", "").isalnum():
            raise ValueError(f"unsafe filter field: {field}")
        rendered = _quote(value) if isinstance(value, str) else json.dumps(value)
        clauses.append(f"{field} == {rendered}")
    return " and ".join(f"({clause})" for clause in clauses)
