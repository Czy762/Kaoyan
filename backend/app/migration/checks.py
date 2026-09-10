"""Pure cross-document consistency checks shared by migration and validation."""
from __future__ import annotations

from typing import Any


ID_FIELDS = {
    "users": "id",
    "profiles": "id",
    "recipes": "recipe_id",
    "meal_plans": "id",
    "conversations": "id",
    "audit_logs": "id",
}


def document_consistency_errors(documents: dict[str, list[dict[str, Any]]]) -> list[str]:
    errors: list[str] = []
    ids: dict[str, set[str]] = {}
    for collection, field_name in ID_FIELDS.items():
        collection_ids = [
            str(document.get(field_name))
            for document in documents.get(collection, [])
            if document.get(field_name) is not None
        ]
        ids[collection] = set(collection_ids)
        if len(collection_ids) != len(ids[collection]):
            errors.append(f"Duplicate {collection}.{field_name} values")

    user_ids = ids.get("users", set())
    for collection in ("profiles", "meal_plans", "conversations"):
        for document in documents.get(collection, []):
            owner_id = str(document.get("owner_id"))
            if owner_id not in user_ids:
                errors.append(f"Orphan owner reference: {collection}/{document.get('id')} -> {owner_id}")

    recipe_ids = ids.get("recipes", set())
    for plan in documents.get("meal_plans", []):
        for recipe_id in plan.get("recipe_ids", []):
            if str(recipe_id) not in recipe_ids:
                errors.append(f"Orphan plan recipe reference: {plan.get('id')} -> {recipe_id}")
    return errors
