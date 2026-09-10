"""Eval router: profile import, single/multi recommend, compliance check."""
from __future__ import annotations
import json
from fastapi import APIRouter, Depends, HTTPException, Request
import uuid

from ..core.config import settings
from ..core.mongo_db import get_mongo
from ..schemas import EvalProfileImport, ProfileOut
from .auth import get_current_user
from ..services.rag_recommender import get_recommender
from ..services.recipe_db import get_active_recipes
from .runtime_common import mongo_from, utcnow

router = APIRouter(prefix="/api/eval", tags=["评测接口"])


@router.post("/profiles/import")
async def import_profiles(body: EvalProfileImport, _user: dict = Depends(get_current_user)):
    """Import profiles for evaluation testing."""
    mongo = await get_mongo().__anext__()
    profiles = body.profiles or []
    count = 0
    for p in profiles:
        pid = p.get("id", f"eval-profile-{uuid.uuid4().hex[:8]}")
        doc = {
            "id": pid,
            "owner_id": "eval-system",
            "name": p.get("name", "测试用户"),
            "age": p.get("age"),
            "sex": p.get("sex", "male"),
            "height_cm": p.get("height_cm"),
            "weight_kg": p.get("weight_kg"),
            "bmi": p.get("bmi"),
            "indicators": p.get("indicators", {}),
            "chronic": p.get("chronic", []),
            "chronic_conditions": p.get("chronic", []),
            "allergens": p.get("allergens", []),
            "preferences": p.get("preferences", {}),
            "nutrition_goals": p.get("nutrition_goals", {}),
            "safety_confirmed": True,
            "version": 1,
            "created_at": utcnow(),
            "updated_at": utcnow(),
        }
        await mongo.profiles.update_one({"id": pid}, {"$set": doc}, upsert=True)
        count += 1
    return {"ok": True, "imported": count}


@router.post("/recommend/single")
async def eval_recommmend_single(body: dict, _user: dict = Depends(get_current_user)):
    """Single profile recommendation for evaluation."""
    profile_id = body.get("profile_id")
    if not profile_id:
        raise HTTPException(status_code=400, detail="缺少profile_id")
    
    mongo = await get_mongo().__anext__()
    profile = await mongo.profiles.find_one({"id": profile_id})
    if not profile:
        raise HTTPException(status_code=404, detail="profile_id不存在")
    
    profile_data = {
        "id": profile["id"],
        "name": profile["name"],
        "age": profile.get("age"),
        "sex": profile.get("sex"),
        "chronic": profile.get("chronic", []),
        "allergens": profile.get("allergens", []),
        "preferences": profile.get("preferences", {}),
        "nutrition_goals": profile.get("nutrition_goals", {}),
    }
    
    recommender = get_recommender()
    import time
    start = time.time()
    result = await recommender.recommend_single(profile_data)
    latency_ms = int((time.time() - start) * 1000)
    
    return {**result, "latency_ms": latency_ms, "profile_id": profile_id}


@router.post("/recommend/multi")
async def eval_recommend_multi(body: dict, _user: dict = Depends(get_current_user)):
    """Multi-profile recommendation for evaluation."""
    group_ids = body.get("group_profile_ids", [])
    if len(group_ids) < 2:
        raise HTTPException(status_code=400, detail="需要至少2个profile_id")
    
    mongo = await get_mongo().__anext__()
    profiles = []
    for pid in group_ids:
        p = await mongo.profiles.find_one({"id": pid})
        if p:
            profiles.append({
                "id": p["id"],
                "name": p["name"],
                "age": p.get("age"),
                "sex": p.get("sex"),
                "chronic": p.get("chronic", []),
                "allergens": p.get("allergens", []),
                "preferences": p.get("preferences", {}),
                "nutrition_goals": p.get("nutrition_goals", {}),
            })
    
    if len(profiles) < 2:
        raise HTTPException(status_code=400, detail="有效profile不足2个")
    
    recommender = get_recommender()
    import time
    start = time.time()
    result = await recommender.recommend_multi(profiles, num_dishes=body.get("num_dishes", 8))
    latency_ms = int((time.time() - start) * 1000)
    
    return {**result, "latency_ms": latency_ms, "group_profile_ids": group_ids}


@router.post("/check-compliance")
async def check_compliance(body: dict, _user: dict = Depends(get_current_user)):
    """Check meal plan compliance with profile constraints."""
    plan_id = body.get("plan_id")
    if not plan_id:
        raise HTTPException(status_code=400, detail="缺少plan_id")
    
    mongo = await get_mongo().__anext__()
    plan = await mongo.meal_plans.find_one({"id": plan_id})
    if not plan:
        raise HTTPException(status_code=404, detail="plan_id不存在")
    
    # Simple compliance check
    dishes = plan.get("dishes", [])
    blacklist = plan.get("blacklist_applied", [])
    issues = []
    for dish in dishes:
        for allergen in blacklist:
            if allergen.lower() in str(dish.get("ingredients", [])).lower():
                issues.append(f"菜品 {dish.get('name')} 含禁食成分: {allergen}")
    
    return {"plan_id": plan_id, "issues": issues, "compliant": len(issues) == 0}


@router.get("/health")
async def health(_user: dict = Depends(get_current_user)):
    """Health check for eval service."""
    return {"status": "ok", "service": "eval"}
