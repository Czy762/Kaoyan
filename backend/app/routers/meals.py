"""Meal plan history and statistics router."""
from __future__ import annotations
import json
from fastapi import APIRouter, Depends, Query
from ..core.mongo_db import get_mongo
from ..schemas import ProfileOut
from .auth import get_current_user

router = APIRouter(prefix="/api/meals", tags=["膳食方案"])


@router.get("/history")
async def get_meal_history(
    kind: str = Query("all"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    mongo = await get_mongo().__anext__()
    owner_id = current_user["user_id"]
    
    where = {"owner_id": owner_id}
    if kind != "all":
        where["kind"] = kind
    
    total = await mongo.meal_plans.count_documents(where)
    skip = (page - 1) * page_size
    cursor = mongo.meal_plans.find(where).sort("created_at", -1).skip(skip).limit(page_size)
    plans = [await _doc_to_out(doc) async for doc in cursor]
    
    return {"items": plans, "total": total, "page": page, "page_size": page_size}


@router.get("/stats")
async def get_meal_stats(current_user: dict = Depends(get_current_user)):
    mongo = await get_mongo().__anext__()
    owner_id = current_user["user_id"]
    
    total_plans = await mongo.meal_plans.count_documents({"owner_id": owner_id})
    single_count = await mongo.meal_plans.count_documents({"owner_id": owner_id, "kind": "single"})
    multi_count = await mongo.meal_plans.count_documents({"owner_id": owner_id, "kind": "multi"})
    
    return {
        "total_plans": total_plans,
        "single_count": single_count,
        "multi_count": multi_count,
    }


async def _doc_to_out(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "kind": doc.get("kind", "single"),
        "dishes": doc.get("dishes", []),
        "total_nutrition": doc.get("total_nutrition", {}),
        "per_person_nutrition": doc.get("per_person_nutrition", []),
        "blacklist_applied": doc.get("blacklist_applied", []),
        "created_at": doc.get("created_at"),
        "notes": doc.get("notes"),
    }
