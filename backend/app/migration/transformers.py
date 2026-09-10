"""Deterministic conversion from legacy records to canonical Mongo documents."""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from backend.app.domain.models import ConversationState, MealPlan, Profile

from .models import LegacyRecord

TRANSFORM_VERSION = "2026-08-13.v1"


@dataclass(slots=True)
class TransformResult:
    documents: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    fatal_errors: list[str] = field(default_factory=list)


def _json_value(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default
    return value


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) and parsed >= 0 else None


def _positive(value: Any) -> float | None:
    parsed = _number(value)
    return parsed if parsed is not None and parsed > 0 else None


def canonical_checksum(value: dict[str, Any]) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def migration_key(record: LegacyRecord) -> str:
    identity = f"{record.source_type}|{record.source_name}|{record.source_id}|{TRANSFORM_VERSION}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def _finish(record: LegacyRecord, document: dict[str, Any]) -> dict[str, Any]:
    clean = dict(document)
    clean["legacy_source_id"] = record.source_id
    clean["_migration"] = {
        "source_type": record.source_type,
        "source_name": record.source_name,
        "source_id": record.source_id,
        "transform_version": TRANSFORM_VERSION,
        "key": migration_key(record),
        "document_checksum": "",
    }
    checksum_payload = {key: value for key, value in clean.items() if key != "_migration"}
    clean["_migration"]["document_checksum"] = canonical_checksum(checksum_payload)
    return clean


def _user(record: LegacyRecord) -> dict[str, Any]:
    source = record.payload
    user_id = str(source.get("user_id") or source.get("id") or record.source_id)
    return _finish(
        record,
        {
            "id": user_id,
            "user_id": user_id,
            "username": source.get("username") or f"legacy-{user_id}",
            "password_hash": source.get("password_hash"),
            "role": source.get("role") or "user",
            "display_name": source.get("display_name") or source.get("name") or user_id,
            "frozen": bool(source.get("frozen", False)),
            "created_at": source.get("created_at"),
        },
    )


def _profile(record: LegacyRecord) -> tuple[dict[str, Any], str]:
    source = record.payload
    profile_id = str(source.get("profile_id") or source.get("id") or record.source_id)
    owner_id = str(source.get("owner_id") or source.get("user_id") or profile_id)
    indicators = _json_value(source.get("indicators"), {})
    if not isinstance(indicators, dict):
        indicators = {}
    height = _positive(source.get("height_cm"))
    weight = _positive(source.get("weight_kg"))
    if height is not None and weight is not None:
        indicators = dict(indicators)
        indicators["bmi"] = round(weight / ((height / 100.0) ** 2), 2)
    model = Profile(
        id=profile_id,
        owner_id=owner_id,
        name=str(source.get("name") or source.get("display_name") or profile_id),
        age=source.get("age"),
        sex=source.get("sex"),
        height_cm=height,
        weight_kg=weight,
        indicators=indicators,
        chronic_conditions=_json_value(source.get("chronic_conditions", source.get("chronic")), []),
        allergens=_json_value(source.get("allergens"), []),
        preferences=_json_value(source.get("preferences"), {}),
        nutrition_goals=_json_value(source.get("nutrition_goals"), {}),
    )
    return _finish(record, model.model_dump(exclude_none=True)), owner_id


NUTRIENT_ALIASES = {
    "calories_kcal": ("calories_kcal", "calories", "kcal"),
    "protein_g": ("protein_g", "protein"),
    "fat_g": ("fat_g", "fat"),
    "carbohydrate_g": ("carbohydrate_g", "carbohydrate", "carbs"),
    "dietary_fiber_g": ("dietary_fiber_g", "dietary_fiber", "fiber"),
    "sodium_mg": ("sodium_mg", "sodium"),
}


def _recipe(record: LegacyRecord) -> dict[str, Any]:
    source = record.payload
    recipe_id = str(source.get("recipe_id") or source.get("id") or record.source_id)
    raw_nutrition = _json_value(source.get("nutrition"), {})
    raw_nutrition = raw_nutrition if isinstance(raw_nutrition, dict) else {}
    nutrition: dict[str, Any] = {}
    for canonical, aliases in NUTRIENT_ALIASES.items():
        for alias in aliases:
            value = _number(raw_nutrition.get(alias))
            if value is not None:
                nutrition[canonical] = value
                break
    basis_amount = _positive(raw_nutrition.get("basis_amount_g"))
    basis_type = raw_nutrition.get("basis_type")
    complete_basis = basis_amount is not None and basis_type in {"per_100g", "per_serving", "per_recipe"}
    nutrition_document: dict[str, Any] = {
        **nutrition,
        "source": raw_nutrition.get("source") or f"legacy:{record.source_name}",
        "estimated": not complete_basis or len(nutrition) < len(NUTRIENT_ALIASES),
    }
    if complete_basis:
        nutrition_document["basis_type"] = basis_type
        nutrition_document["basis_amount_g"] = basis_amount
    if "confidence" in raw_nutrition and _number(raw_nutrition.get("confidence")) is not None:
        nutrition_document["confidence"] = min(1.0, float(raw_nutrition["confidence"]))
    steps = source.get("steps", [])
    if isinstance(steps, str):
        steps = [part.strip() for part in steps.split("；") if part.strip()]
    document = {
        "recipe_id": recipe_id,
        "name": str(source.get("name") or recipe_id),
        "nutrition": nutrition_document,
        "ingredients": list(_json_value(source.get("ingredients"), [])),
        "steps": list(steps or []),
        "allergens": list(_json_value(source.get("allergens"), [])),
        "tags": list(_json_value(source.get("tags"), [])),
        "cuisine": str(source.get("cuisine") or ""),
        "category": str(source.get("category") or ""),
        "suitable_for": list(_json_value(source.get("suitable_for"), [])),
        "forbidden_conditions": list(_json_value(source.get("forbidden_conditions"), [])),
        "is_enabled": bool(source.get("is_enabled", True)),
    }
    return _finish(record, document)


def _recipe_ids(source: dict[str, Any]) -> list[str]:
    raw = _json_value(source.get("recipe_ids", source.get("dishes")), [])
    result: list[str] = []
    for value in raw if isinstance(raw, list) else []:
        if isinstance(value, dict):
            value = value.get("recipe_id") or value.get("id")
        if value is not None:
            result.append(str(value))
    return result


def _plan(record: LegacyRecord) -> tuple[dict[str, Any], str]:
    source = record.payload
    plan_id = str(source.get("plan_id") or source.get("id") or record.source_id)
    owner_id = str(source.get("owner_id") or source.get("user_id") or "legacy-unknown-owner")
    notes = source.get("notes")
    model = MealPlan(
        id=plan_id,
        owner_id=owner_id,
        profile_ids=[str(value) for value in _json_value(source.get("profile_ids", source.get("group_profile_ids")), [])],
        recipe_ids=_recipe_ids(source),
        meal_type=str(source.get("meal_type") or source.get("kind") or ""),
        total_nutrition=_json_value(source.get("total_nutrition"), {}),
        notes=[notes] if isinstance(notes, str) and notes else list(notes or []),
    )
    document = model.model_dump(exclude_none=True)
    document["legacy_params"] = _json_value(source.get("params"), {})
    return _finish(record, document), owner_id


def _conversation(record: LegacyRecord, owner_id: str | None = None) -> tuple[dict[str, Any], str]:
    source = record.payload
    resolved_owner = str(owner_id or source.get("owner_id") or source.get("user_id") or "legacy-dialog-owner")
    conversation_id = str(
        source.get("conversation_id")
        or source.get("session_id")
        or source.get("session_key")
        or record.source_id
    )
    turns = source.get("turns")
    if turns is None and record.collection == "session_turns":
        turns = [
            {
                "turn": source.get("turn"),
                "utterance": source.get("utterance"),
                "response": source.get("response"),
                "menu_state": _json_value(source.get("menu_state"), None),
                "latency_ms": source.get("latency_ms"),
                "created_at": source.get("created_at"),
            }
        ]
    model = ConversationState(
        id=conversation_id,
        owner_id=resolved_owner,
        profile_ids=[str(value) for value in source.get("profile_ids", [])],
        state={"turns": turns or [], "legacy_session_key": source.get("session_key")},
    )
    return _finish(record, model.model_dump(exclude_none=True)), resolved_owner


def _synthetic_user(owner_id: str, source_name: str) -> LegacyRecord:
    return LegacyRecord(
        collection="users",
        source_type="synthetic",
        source_name=source_name,
        source_id=owner_id,
        payload={"id": owner_id, "username": f"legacy-{owner_id}", "display_name": owner_id},
    )


def transform_records(records: list[LegacyRecord]) -> TransformResult:
    documents: dict[str, list[dict[str, Any]]] = defaultdict(list)
    warnings: list[str] = []
    fatal_errors: list[str] = []
    owner_ids: set[str] = set()

    session_groups: dict[tuple[str, str], list[LegacyRecord]] = defaultdict(list)
    for record in records:
        try:
            if record.collection == "users":
                document = _user(record)
                owner_ids.add(document["id"])
                documents["users"].append(document)
            elif record.collection == "profiles":
                document, owner_id = _profile(record)
                owner_ids.add(owner_id)
                documents["profiles"].append(document)
            elif record.collection == "recipes":
                documents["recipes"].append(_recipe(record))
            elif record.collection == "meal_plans":
                document, owner_id = _plan(record)
                owner_ids.add(owner_id)
                documents["meal_plans"].append(document)
            elif record.collection == "conversations":
                document, owner_id = _conversation(record)
                owner_ids.add(owner_id)
                documents["conversations"].append(document)
            elif record.collection == "session_turns":
                owner = str(record.payload.get("user_id") or "legacy-unknown-owner")
                session = str(record.payload.get("session_key") or record.source_id)
                owner_ids.add(owner)
                session_groups[(owner, session)].append(record)
            elif record.collection == "audit_logs":
                documents["audit_logs"].append(_finish(record, dict(record.payload)))
        except Exception as exc:
            fatal_errors.append(f"{record.source_name}/{record.source_id}: {type(exc).__name__}: {exc}")

    for (owner, session), turns in session_groups.items():
        ordered = sorted(turns, key=lambda item: int(item.payload.get("turn") or 0))
        merged = dict(ordered[0].payload)
        merged["session_key"] = session
        merged["turns"] = [
            {
                "turn": item.payload.get("turn"),
                "utterance": item.payload.get("utterance"),
                "response": item.payload.get("response"),
                "menu_state": _json_value(item.payload.get("menu_state"), None),
                "latency_ms": item.payload.get("latency_ms"),
                "created_at": item.payload.get("created_at"),
            }
            for item in ordered
        ]
        grouped = LegacyRecord(
            collection="conversations",
            source_type="sqlite",
            source_name=ordered[0].source_name,
            source_id=f"{owner}:{session}",
            payload=merged,
        )
        document, _ = _conversation(grouped, owner)
        documents["conversations"].append(document)

    existing_users = {document["id"] for document in documents["users"]}
    for owner_id in sorted(owner_ids - existing_users):
        synthetic = _synthetic_user(owner_id, "derived-owner-reference")
        documents["users"].append(_user(synthetic))
        warnings.append(f"Created a minimal legacy owner document for unresolved owner_id={owner_id}")

    id_fields = {
        "users": "id",
        "profiles": "id",
        "recipes": "recipe_id",
        "meal_plans": "id",
        "conversations": "id",
        "audit_logs": "id",
    }
    for collection, collection_documents in documents.items():
        field_name = id_fields[collection]
        seen: dict[str, str] = {}
        for document in collection_documents:
            identifier = str(document.get(field_name))
            prior = seen.get(identifier)
            key = document["_migration"]["key"]
            if prior is not None and prior != key:
                fatal_errors.append(f"Duplicate canonical {collection}.{field_name}={identifier}")
            seen[identifier] = key

    return TransformResult(
        documents={name: values for name, values in sorted(documents.items())},
        warnings=warnings,
        fatal_errors=fatal_errors,
    )
