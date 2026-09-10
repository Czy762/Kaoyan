"""Versioned owner-scoped meal-plan mutation endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..safety.models import ConstraintStatus, RecipeCandidate, SafetyConstraint
from ..safety.validator import RecipeAllowlist, SafetyEngine, SafetyValidationError
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, require_owned, utcnow

router = APIRouter(prefix="/api/plans", tags=["plans"])


class AdjustmentRequest(BaseModel):
    adjustment: str = Field(min_length=1, max_length=4000)
    expected_version: int = Field(ge=1)


class SaveRequest(BaseModel):
    expected_version: int | None = Field(default=None, ge=1)


def recipe_candidate(document: dict[str, Any]) -> RecipeCandidate:
    nutrition = document.get("nutrition") or {}
    numeric_nutrition = {key: float(value) for key, value in nutrition.items() if isinstance(value, (int, float))}
    return RecipeCandidate(
        recipe_id=str(document.get("recipe_id") or document.get("id")),
        name=str(document.get("name") or "unnamed recipe"),
        ingredients=list(document.get("ingredients") or []),
        allergens=list(document.get("allergens") or []),
        forbidden_conditions=list(document.get("forbidden_conditions") or []),
        is_enabled=document.get("is_enabled") is True or document.get("enabled") is True,
        safety_complete=document.get("safety_complete") is True,
        nutrition=numeric_nutrition or None,
    )


def profile_constraint(profile: dict[str, Any]) -> SafetyConstraint:
    status = ConstraintStatus.CONFIRMED if profile.get("safety_confirmed", True) else ConstraintStatus.UNCERTAIN
    return SafetyConstraint(
        subject_id=str(profile.get("id")), allergens=set(profile.get("allergens") or []),
        forbidden_ingredients=set(profile.get("forbidden_ingredients") or []),
        forbidden_conditions=set(profile.get("chronic_conditions") or profile.get("chronic") or []),
        disabled_recipe_ids=set(profile.get("disabled_recipe_ids") or []), status=status,
    )


async def validate_plan_recipes(mongo, plan: dict[str, Any], owner_id: str) -> list[str]:
    recipe_ids = list(dict.fromkeys(plan.get("recipe_ids") or [
        item.get("recipe_id") for item in plan.get("dishes", []) if isinstance(item, dict) and item.get("recipe_id")
    ]))
    if not recipe_ids:
        raise HTTPException(status_code=409, detail="plan has no canonical recipe IDs")
    cursor = mongo.recipes.find({
        "recipe_id": {"$in": recipe_ids},
        "$or": [{"is_enabled": True}, {"enabled": True}],
    })
    candidates = [recipe_candidate(item) async for item in cursor]
    if {item.recipe_id for item in candidates} != set(recipe_ids):
        raise HTTPException(status_code=409, detail="plan references unknown or disabled recipes")
    profile_ids = plan.get("profile_ids") or plan.get("group_profile_ids") or []
    profiles = [item async for item in mongo.profiles.find({"id": {"$in": profile_ids}, "owner_id": owner_id})]
    if len(profiles) != len(set(profile_ids)):
        raise HTTPException(status_code=404, detail="profile not found")
    constraints = SafetyEngine().union_constraints([profile_constraint(item) for item in profiles])
    validation = SafetyEngine().pre_validate(candidates, constraints)
    try:
        RecipeAllowlist(validation.allowed_recipe_ids).require_subset(recipe_ids)
    except SafetyValidationError as exc:
        raise HTTPException(status_code=409, detail={
            "message": "plan failed safety validation",
            "issues": [issue.model_dump(mode="json") for issue in validation.issues],
        }) from exc
    return recipe_ids


@router.post("/{plan_id}/adjustments")
async def adjust_plan(
    plan_id: str, body: AdjustmentRequest, request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    plan = await require_owned(mongo, "meal_plans", plan_id, owner_id)
    await validate_plan_recipes(mongo, plan, owner_id)
    adjustment = {
        "id": new_id("adjustment"), "text": body.adjustment, "created_at": utcnow(),
        "from_version": body.expected_version,
    }
    result = await mongo.meal_plans.find_one_and_update(
        {"id": plan_id, "owner_id": owner_id, "version": body.expected_version},
        {"$push": {"adjustments": adjustment}, "$inc": {"version": 1}, "$set": {"updated_at": utcnow()}},
        return_document=True,
    )
    if result is None:
        raise HTTPException(status_code=409, detail="plan version conflict")
    return public_document(result)


@router.post("/{plan_id}/save")
async def save_plan(plan_id: str, request: Request, body: SaveRequest | None = None, current_user: dict = Depends(get_current_user)):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    plan = await require_owned(mongo, "meal_plans", plan_id, owner_id)
    if body is not None and body.expected_version is not None and plan.get("version", 1) != body.expected_version:
        raise HTTPException(status_code=409, detail="plan version conflict")
    recipe_ids = await validate_plan_recipes(mongo, plan, owner_id)
    now = utcnow()
    await mongo.plan_versions.update_one(
        {"plan_id": plan_id, "version": plan.get("version", 1)},
        {"$setOnInsert": {
            "id": new_id("plan-version"), "plan_id": plan_id, "owner_id": owner_id,
            "version": plan.get("version", 1), "snapshot": public_document(plan), "created_at": now,
        }}, upsert=True,
    )
    await mongo.meal_plans.update_one(
        {"id": plan_id, "owner_id": owner_id},
        {"$set": {"status": "saved", "saved_at": now, "updated_at": now, "recipe_ids": recipe_ids}},
    )
    return {"id": plan_id, "status": "saved", "version": plan.get("version", 1), "recipe_ids": recipe_ids}


@router.delete("/{plan_id}", status_code=204)
async def delete_plan(plan_id: str, request: Request, current_user: dict = Depends(get_current_user)):
    mongo = mongo_from(request)
    result = await mongo.meal_plans.delete_one({"id": plan_id, "owner_id": current_user["user_id"]})
    if result.deleted_count != 1:
        raise HTTPException(status_code=404, detail="meal_plan not found")
    return None
