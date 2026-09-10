"""Persistent 3/7/30-day period plan API backed by the planning core."""
from __future__ import annotations

from datetime import date
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field, model_validator

from ..core.config import settings
from ..period_plans.models import Checkin, MealLockStatus, PeriodPlan, PeriodPlanRequest, ReplanRequest
from ..period_plans.service import CheckinService
from ..retrieval.models import CandidateRecipe
from ..safety.validator import SafetyEngine
from .auth import get_current_user
from .plans import profile_constraint
from .runtime_common import mongo_from, new_id, services_from, utcnow

router = APIRouter(prefix="/api/period-plans", tags=["period-plans"])


class CreatePeriodPlanRequest(BaseModel):
    duration_days: Literal[3, 7, 30] = 7
    start_date: date = Field(default_factory=date.today)
    profile_ids: list[str] = Field(default_factory=list, max_length=20)
    meal_types: list[str] = Field(default_factory=lambda: ["breakfast", "lunch", "dinner"])

    @model_validator(mode="before")
    @classmethod
    def accept_frontend_aliases(cls, value):
        if isinstance(value, dict):
            value = dict(value)
            if "days" in value and "duration_days" not in value:
                value["duration_days"] = value["days"]
            if "profile_id" in value and "profile_ids" not in value:
                value["profile_ids"] = [value["profile_id"]]
            value.pop("days", None)
            value.pop("profile_id", None)
        return value

    @model_validator(mode="after")
    def require_profiles(self):
        if not self.profile_ids:
            raise ValueError("profile_ids must not be empty")
        return self


class ReplanBody(BaseModel):
    expected_version: int = Field(ge=1)
    affected_slot_ids: list[str] = Field(default_factory=list)
    affected_recipe_ids: list[str] = Field(default_factory=list)
    reason: str = Field(default="user adjustment", max_length=500)
    target: dict[str, Any] = Field(default_factory=dict)


class LocksBody(BaseModel):
    expected_version: int = Field(ge=1)
    slot_ids: list[str] = Field(default_factory=list)
    locked: bool = True
    locks: list[dict[str, Any]] = Field(default_factory=list)


class CheckinBody(BaseModel):
    expected_version: int = Field(ge=1)
    profile_id: Optional[str] = None
    adherence: Optional[float] = Field(default=None, ge=0, le=1)
    energy_level: Optional[int] = Field(default=None, ge=1, le=5)
    hunger_level: Optional[int] = Field(default=None, ge=1, le=5)
    notes: str = Field(default="", max_length=2000)
    structured: dict[str, Any] = Field(default_factory=dict)
    date: Optional[date] = None
    meal_type: Optional[str] = None
    status: Optional[str] = None
    portion_ratio: Optional[float] = Field(default=None, ge=0)
    satiety: Optional[int] = Field(default=None, ge=1, le=5)
    feedback: str = Field(default="", max_length=2000)


def _candidate(document: dict[str, Any]) -> CandidateRecipe:
    return CandidateRecipe(
        recipe_id=str(document.get("recipe_id") or document.get("id")),
        name=str(document.get("name") or "unnamed recipe"),
        ingredients=list(document.get("ingredients") or []), allergens=list(document.get("allergens") or []),
        forbidden_conditions=list(document.get("forbidden_conditions") or []), tags=list(document.get("tags") or []),
        cuisine=str(document.get("cuisine") or ""), category=str(document.get("category") or ""),
        nutrition=document.get("nutrition"), is_enabled=True,
        safety_complete=document.get("safety_complete") is True,
        prep_time_minutes=document.get("prep_time_minutes"), cooking_method=str(document.get("cooking_method") or ""),
        serving_weight_g=document.get("serving_weight_g"), food_groups=frozenset(document.get("food_groups") or []),
        temperature=document.get("temperature") if document.get("temperature") in {"hot", "cold", "ambient", "unknown"} else "unknown",
        protein_kind=document.get("protein_kind") if document.get("protein_kind") in {"meat", "vegetarian", "unknown"} else "unknown",
        retrieval_score=float(document.get("retrieval_score") or 0),
    )


async def _profiles(mongo, profile_ids: list[str], owner_id: str) -> list[dict[str, Any]]:
    result = [item async for item in mongo.profiles.find({"id": {"$in": profile_ids}, "owner_id": owner_id})]
    if len(result) != len(set(profile_ids)):
        raise HTTPException(status_code=404, detail="profile not found")
    return result


async def _candidates(mongo) -> list[CandidateRecipe]:
    cursor = mongo.recipes.find({
        "$or": [{"is_enabled": True}, {"enabled": True}], "safety_complete": True,
    }).limit(200)
    return [_candidate(item) async for item in cursor]


async def _load_plan(mongo, plan_id: str, owner_id: str) -> tuple[dict[str, Any], PeriodPlan]:
    document = await mongo.period_plans.find_one({"id": plan_id, "owner_id": owner_id})
    if document is None:
        raise HTTPException(status_code=404, detail="period plan not found")
    return document, PeriodPlan.model_validate(document["plan"])


def _public_plan(plan: PeriodPlan) -> dict[str, Any]:
    payload = plan.model_dump(mode="json")
    checkins = payload.get("checkins", [])
    days: dict[str, list[dict[str, Any]]] = {}
    for meal in payload["meals"]:
        meal["locked"] = meal.get("lock_status") == "locked"
        meal["checkin"] = next((item for item in checkins if
            item.get("structured", {}).get("date") == meal["day"] and
            item.get("structured", {}).get("meal_type") == meal["meal_type"]
        ), None)
        days.setdefault(meal["day"], []).append(meal)
    return {
        **payload, "id": plan.plan_id, "version": plan.current_version,
        "days": [{"date": day, "meals": meals} for day, meals in sorted(days.items())],
    }


async def _claim(request: Request, owner_id: str, scope: str, key: Optional[str]) -> None:
    if not key:
        return
    claimed = await request.app.state.services.redis.claim_idempotency(
        f"{settings.REDIS_KEY_PREFIX}:idempotency:{owner_id}:{scope}:{key}", settings.IDEMPOTENCY_TTL_SECONDS,
    )
    if not claimed:
        raise HTTPException(status_code=409, detail="duplicate idempotency key")


@router.post("")
async def create_period_plan(
    body: CreatePeriodPlanRequest, request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _claim(request, owner_id, "create-period", idempotency_key)
    await _profiles(mongo, body.profile_ids, owner_id)
    candidates = await _candidates(mongo)
    if not candidates:
        raise HTTPException(status_code=503, detail="no enabled safety-complete recipes available")
    plan_id = new_id("period")
    builder = services_from(request).period_plan_builder
    if builder is None:
        raise HTTPException(status_code=503, detail="period planning runtime unavailable")
    plan = await builder.build(PeriodPlanRequest(
        plan_id=plan_id, owner_id=owner_id, duration_days=body.duration_days, start_date=body.start_date,
        meal_types=tuple(body.meal_types), participant_ids=tuple(body.profile_ids), candidates=candidates,
    ))
    now = utcnow()
    await mongo.period_plans.insert_one({
        "id": plan_id, "owner_id": owner_id, "profile_ids": body.profile_ids,
        "version": plan.current_version, "plan": plan.model_dump(mode="json"), "created_at": now, "updated_at": now,
    })
    await mongo.plan_versions.insert_one({
        "id": new_id("period-version"), "plan_id": plan_id, "owner_id": owner_id,
        "version": plan.current_version, "snapshot": plan.model_dump(mode="json"), "created_at": now,
    })
    return _public_plan(plan)


@router.get("/{plan_id}")
async def get_period_plan(plan_id: str, request: Request, current_user: dict = Depends(get_current_user)):
    _, plan = await _load_plan(mongo_from(request), plan_id, current_user["user_id"])
    return _public_plan(plan)


@router.post("/{plan_id}/replan")
async def replan_period(
    plan_id: str, body: ReplanBody, request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _claim(request, owner_id, f"replan:{plan_id}", idempotency_key)
    document, plan = await _load_plan(mongo, plan_id, owner_id)
    if document.get("version") != body.expected_version:
        raise HTTPException(status_code=409, detail="period plan version conflict")
    profiles = await _profiles(mongo, document.get("profile_ids", []), owner_id)
    constraints = SafetyEngine().union_constraints([profile_constraint(item) for item in profiles])
    replanner = services_from(request).period_replanner
    if replanner is None:
        raise HTTPException(status_code=503, detail="period replanning runtime unavailable")
    result = await replanner.replan(ReplanRequest(
        plan=plan, candidates=await _candidates(mongo), constraints=constraints,
        affected_slot_ids=frozenset([
            *body.affected_slot_ids,
            *( [f"{body.target.get('date')}:{body.target.get('meal_type')}"] if body.target.get("date") and body.target.get("meal_type") else [] ),
        ]), affected_recipe_ids=frozenset(body.affected_recipe_ids),
        reason=body.reason,
    ))
    replacement = await mongo.period_plans.update_one(
        {"id": plan_id, "owner_id": owner_id, "version": body.expected_version},
        {"$set": {"plan": result.plan.model_dump(mode="json"), "version": result.plan.current_version, "updated_at": utcnow()}},
    )
    if replacement.matched_count != 1:
        raise HTTPException(status_code=409, detail="period plan version conflict")
    await mongo.plan_versions.update_one(
        {"plan_id": plan_id, "version": result.plan.current_version},
        {"$setOnInsert": {"id": new_id("period-version"), "plan_id": plan_id, "owner_id": owner_id,
                          "version": result.plan.current_version, "snapshot": result.plan.model_dump(mode="json"), "created_at": utcnow()}},
        upsert=True,
    )
    return {**result.model_dump(mode="json", exclude={"plan"}), "plan": _public_plan(result.plan), "version": result.plan.current_version}


@router.post("/{plan_id}/locks")
async def update_locks(plan_id: str, body: LocksBody, request: Request, current_user: dict = Depends(get_current_user)):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    document, plan = await _load_plan(mongo, plan_id, owner_id)
    if document.get("version") != body.expected_version:
        raise HTTPException(status_code=409, detail="period plan version conflict")
    requested = set(body.slot_ids)
    lock_values = {
        str(item.get("slot_id") or item.get("id") or (
            f"{item.get('date')}:{item.get('meal_type')}" if item.get("date") and item.get("meal_type") else ""
        )): bool(item.get("locked", True)) for item in body.locks
    }
    requested.update(key for key in lock_values if key)
    if not requested:
        raise HTTPException(status_code=400, detail="no meal locks supplied")
    found = set()
    for meal in plan.meals:
        if meal.slot_id in requested:
            found.add(meal.slot_id)
            should_lock = lock_values.get(meal.slot_id, body.locked)
            meal.lock_status = MealLockStatus.LOCKED if should_lock else MealLockStatus.UNLOCKED
            meal.lock_reason = "user" if should_lock else None
    if found != requested:
        raise HTTPException(status_code=404, detail="meal slot not found")
    plan.current_version += 1
    result = await mongo.period_plans.update_one(
        {"id": plan_id, "owner_id": owner_id, "version": body.expected_version},
        {"$set": {"plan": plan.model_dump(mode="json"), "version": plan.current_version, "updated_at": utcnow()}},
    )
    if result.matched_count != 1:
        raise HTTPException(status_code=409, detail="period plan version conflict")
    return _public_plan(plan)


@router.post("/{plan_id}/checkins")
async def add_checkin(
    plan_id: str, body: CheckinBody, request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _claim(request, owner_id, f"checkin:{plan_id}", idempotency_key)
    document, plan = await _load_plan(mongo, plan_id, owner_id)
    profile_id = body.profile_id or next(iter(document.get("profile_ids", [])), None)
    if document.get("version") != body.expected_version or profile_id not in document.get("profile_ids", []):
        raise HTTPException(status_code=409, detail="period plan version conflict or profile mismatch")
    structured = {**body.structured, "date": body.date.isoformat() if body.date else None,
                  "meal_type": body.meal_type, "status": body.status, "portion_ratio": body.portion_ratio,
                  "satiety": body.satiety, "feedback": body.feedback}
    adherence = body.adherence if body.adherence is not None else (
        min(1.0, body.portion_ratio) if body.portion_ratio is not None else None
    )
    checkin = Checkin(checkin_id=new_id("checkin"), profile_id=profile_id, adherence=adherence,
                      energy_level=body.energy_level, hunger_level=body.hunger_level,
                      notes=body.notes or body.feedback, structured=structured)
    plan, proposal = CheckinService().add_checkin(plan, checkin)
    plan.current_version += 1
    result = await mongo.period_plans.update_one(
        {"id": plan_id, "owner_id": owner_id, "version": body.expected_version},
        {"$set": {"plan": plan.model_dump(mode="json"), "version": plan.current_version, "updated_at": utcnow()}},
    )
    if result.matched_count != 1:
        raise HTTPException(status_code=409, detail="period plan version conflict")
    await mongo.checkins.insert_one({
        "id": checkin.checkin_id, "plan_id": plan_id, "owner_id": owner_id,
        **checkin.model_dump(mode="json"), "memory_proposal": proposal.model_dump(mode="json"), "created_at": utcnow(),
    })
    return {"checkin": checkin.model_dump(mode="json"), "memory_candidate": proposal.model_dump(mode="json"), "version": plan.current_version, "plan": _public_plan(plan)}


@router.get("/{plan_id}/nutrition")
async def get_nutrition(plan_id: str, request: Request, current_user: dict = Depends(get_current_user)):
    _, plan = await _load_plan(mongo_from(request), plan_id, current_user["user_id"])
    return {"plan_id": plan_id, "version": plan.current_version, "trends": [item.model_dump(mode="json") for item in plan.nutrition_trends]}
