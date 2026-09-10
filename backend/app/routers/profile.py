"""Profile router: CRUD for user health profiles."""
from __future__ import annotations
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from ..core.config import settings
from ..core.mongo_db import get_mongo
from ..schemas import ProfileCreate, ProfileUpdate, ProfileOut, ProfileListResponse
from .auth import get_current_user
from .runtime_common import mongo_from, utcnow

router = APIRouter(prefix="/api/profiles", tags=["健康档案"])


@router.get("", response_model=ProfileListResponse)
async def list_profiles(
    current_user: dict = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    mongo = await get_mongo().__anext__()
    owner_id = current_user["user_id"]
    
    # Count
    total = await mongo.profiles.count_documents({"owner_id": owner_id})
    
    # List with pagination
    skip = (page - 1) * page_size
    cursor = mongo.profiles.find({"owner_id": owner_id}).sort("updated_at", -1).skip(skip).limit(page_size)
    items = [await _doc_to_out(doc) async for doc in cursor]
    
    return ProfileListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=ProfileOut)
async def create_profile(
    body: ProfileCreate,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = await get_mongo().__anext__()
    pid = f"profile-{uuid.uuid4().hex[:8]}"
    height = body.height_cm or 0
    weight = body.weight_kg or 0
    bmi = round(weight / ((height/100)**2), 1) if height and weight else None
    now = utcnow()
    
    doc = {
        "id": pid,
        "owner_id": current_user["user_id"],
        "name": body.name,
        "age": body.age,
        "sex": body.sex,
        "height_cm": body.height_cm,
        "weight_kg": body.weight_kg,
        "bmi": bmi,
        "indicators": body.indicators,
        "chronic": body.chronic,
        "chronic_conditions": body.chronic,
        "allergens": body.allergens,
        "preferences": body.preferences,
        "nutrition_goals": body.nutrition_goals,
        "safety_confirmed": True,
        "version": 1,
        "created_at": now,
        "updated_at": now,
    }
    await mongo.profiles.insert_one(doc)
    return ProfileOut(**doc)


@router.get("/{profile_id}", response_model=ProfileOut)
async def get_profile(
    profile_id: str,
    current_user: dict = Depends(get_current_user),
):
    mongo = await get_mongo().__anext__()
    p = await mongo.profiles.find_one({"id": profile_id, "owner_id": current_user["user_id"]})
    if not p:
        raise HTTPException(status_code=404, detail="档案不存在或无权访问")
    return await _doc_to_out(p)


@router.put("/{profile_id}", response_model=ProfileOut)
async def update_profile(
    profile_id: str,
    body: ProfileUpdate,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = await get_mongo().__anext__()
    # Check ownership
    p = await mongo.profiles.find_one({"id": profile_id, "owner_id": current_user["user_id"]})
    if not p:
        raise HTTPException(status_code=404, detail="档案不存在或无权访问")
    
    height = body.height_cm or 0
    weight = body.weight_kg or 0
    bmi = round(weight / ((height/100)**2), 1) if height and weight else None
    now = utcnow()
    
    result = await mongo.profiles.update_one(
        {"id": profile_id, "owner_id": current_user["user_id"]},
        {"$set": {
            "name": body.name,
            "age": body.age,
            "sex": body.sex,
            "height_cm": body.height_cm,
            "weight_kg": body.weight_kg,
            "bmi": bmi,
            "indicators": body.indicators,
            "chronic": body.chronic,
            "chronic_conditions": body.chronic,
            "allergens": body.allergens,
            "preferences": body.preferences,
            "nutrition_goals": body.nutrition_goals,
            "safety_confirmed": True,
            "updated_at": now,
        }, "$inc": {"version": 1}}
    )
    if result.matched_count != 1:
        raise HTTPException(status_code=409, detail="档案已被修改")
    
    # Return updated doc
    updated = await mongo.profiles.find_one({"id": profile_id})
    return await _doc_to_out(updated)


@router.delete("/{profile_id}")
async def delete_profile(
    profile_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = await get_mongo().__anext__()
    result = await mongo.profiles.delete_one({
        "id": profile_id,
        "owner_id": current_user["user_id"]
    })
    if result.deleted_count != 1:
        raise HTTPException(status_code=404, detail="档案不存在或无权访问")
    return {"ok": True}


async def _doc_to_out(doc: dict) -> ProfileOut:
    return ProfileOut(
        id=doc["id"],
        owner_id=doc["owner_id"],
        name=doc["name"],
        age=doc.get("age"),
        sex=doc.get("sex"),
        height_cm=doc.get("height_cm"),
        weight_kg=doc.get("weight_kg"),
        bmi=doc.get("bmi"),
        indicators=doc.get("indicators", {}),
        chronic=doc.get("chronic", []),
        allergens=doc.get("allergens", []),
        preferences=doc.get("preferences", {}),
        nutrition_goals=doc.get("nutrition_goals", {}),
        updated_at=doc.get("updated_at"),
    )
