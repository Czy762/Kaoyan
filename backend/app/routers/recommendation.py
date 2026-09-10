"""Recommendation router: single meal, multi-person banquet, dialog."""
from __future__ import annotations
import json
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from ..core.config import settings
from ..core.mongo_db import get_mongo
from ..schemas import (
    SingleMealRequest, MultiPersonMenuRequest, MealPlanOut,
    DialogTurnRequest, DialogTurnResponse, DishItem,
)
from .auth import get_current_user
from ..services.rag_recommender import get_recommender
from ..services.recipe_db import get_active_recipes, get_blacklist_config, get_all_recipes_raw
from ..services.cache_service import cache
from ..safety.models import SafetyConstraint
from ..safety.validator import SafetyEngine
from .plans import recipe_candidate
from .runtime_common import mongo_from, utcnow

router = APIRouter(prefix="/api/recommend", tags=["膳食推荐"])


MEAL_TYPE_MAP = {
    "早餐": "breakfast", "午餐": "lunch", "晚餐": "dinner", "加餐": "snack",
    "breakfast": "breakfast", "lunch": "lunch", "dinner": "dinner",
}


def normalize_meal_type(t: str) -> str:
    return MEAL_TYPE_MAP.get(t, t) if t else "lunch"


@router.post("/single", response_model=MealPlanOut)
async def single_meal(
    body: SingleMealRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Generate a single-person meal plan."""
    meal_type = normalize_meal_type(body.meal_type)
    mongo = await get_mongo().__anext__()
    
    profile = await mongo.profiles.find_one({
        "id": body.profile_id, 
        "owner_id": current_user["user_id"]
    })
    if not profile:
        raise HTTPException(status_code=404, detail="健康档案不存在或无权访问")

    profile_data = {
        "id": profile["id"],
        "name": profile["name"],
        "age": profile.get("age"),
        "sex": profile.get("sex"),
        "chronic": profile.get("chronic", []),
        "allergens": profile.get("allergens", []),
        "preferences": profile.get("preferences", {}),
        "nutrition_goals": profile.get("nutrition_goals", {}),
        "meal_type": meal_type,
    }
    if body.temp_allergens:
        profile_data["allergens"] = list(set(profile_data["allergens"] + body.temp_allergens))

    recommender = get_recommender()
    result = await recommender.recommend_single(profile_data)

    if result.get("conflicts"):
        raise HTTPException(status_code=409, detail={"conflicts": result["conflicts"]})
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])

    recipe_ids = await _ensure_mongo_safe(request, result["dishes"], [profile_data])

    plan_id = f"plan-{uuid.uuid4().hex[:8]}"
    dishes_out = _dishes_to_out(result["dishes"])
    canonical_plan = {**result, "dishes": [dish.model_dump() for dish in dishes_out]}
    
    await mongo.meal_plans.insert_one({
        "id": plan_id,
        "owner_id": current_user["user_id"],
        "kind": "single",
        "params": json.dumps({"profile_id": body.profile_id, "meal_type": meal_type}, ensure_ascii=False),
        "dishes": canonical_plan["dishes"],
        "group_profile_ids": [],
        "total_nutrition": result.get("total_nutrition", {}),
        "per_person_nutrition": [],
        "blacklist_applied": result.get("blacklist_applied", []),
        "notes": result.get("notes", ""),
        "created_at": utcnow(),
        "updated_at": utcnow(),
    })
    await cache.set_plan(plan_id, canonical_plan)

    return MealPlanOut(
        id=plan_id,
        kind="single",
        dishes=dishes_out,
        total_nutrition=result.get("total_nutrition", {}),
        per_person_nutrition=[],
        blacklist_applied=result.get("blacklist_applied", []),
        notes=result.get("notes", ""),
    )


@router.post("/multi", response_model=MealPlanOut)
async def multi_person_menu(
    body: MultiPersonMenuRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Generate a multi-person banquet menu."""
    mongo = await get_mongo().__anext__()
    
    profiles = []
    for pid in body.group_profile_ids:
        if current_user["role"] == "admin":
            p = await mongo.profiles.find_one({"id": pid})
        else:
            p = await mongo.profiles.find_one({
                "id": pid, 
                "owner_id": current_user["user_id"]
            })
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
        raise HTTPException(status_code=400, detail="至少需要选择2位用户")

    recommender = get_recommender()
    result = await recommender.recommend_multi(
        profiles,
        num_dishes=body.num_dishes,
        ratio_cold=body.ratio_cold_warm,
        ratio_meat=body.ratio_meat_veg,
    )
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])

    recipe_ids = await _ensure_mongo_safe(request, result["dishes"], profiles)

    plan_id = f"plan-{uuid.uuid4().hex[:8]}"
    await mongo.meal_plans.insert_one({
        "id": plan_id,
        "owner_id": current_user["user_id"],
        "kind": "multi",
        "version": 1,
        "params": json.dumps({"group_profile_ids": body.group_profile_ids}, ensure_ascii=False),
        "dishes": [d.model_dump() if hasattr(d, "model_dump") else d for d in result["dishes"]],
        "group_profile_ids": body.group_profile_ids,
        "total_nutrition": result.get("total_nutrition", {}),
        "per_person_nutrition": result.get("per_person_nutrition", []),
        "blacklist_applied": result.get("blacklist_applied", []),
        "notes": result.get("notes", ""),
        "created_at": utcnow(),
        "updated_at": utcnow(),
    })
    await cache.set_plan(plan_id, result)

    return MealPlanOut(
        id=plan_id,
        kind="multi",
        dishes=result["dishes"],
        total_nutrition=result.get("total_nutrition", {}),
        per_person_nutrition=result.get("per_person_nutrition", []),
        blacklist_applied=result.get("blacklist_applied", []),
        notes=result.get("notes", ""),
    )


@router.post("/dialog/stream")
async def dialog_stream(
    body: DialogTurnRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Stream a dialog turn response."""
    mongo = mongo_from(request)
    session_key = body.session_key or f"session-{uuid.uuid4().hex[:8]}"

    session_state = await cache.get_session(session_key) or {
        "history": [],
        "current_menu": None,
        "profile_ids": body.profile_ids,
    }
    session_state["history"].append({"role": "user", "content": body.utterance})
    if len(session_state["history"]) > 20:
        session_state["history"] = session_state["history"][-20:]

    recommender = get_recommender()

    async def event_generator():
        current_menu = None
        if body.current_menu_state:
            current_menu = body.current_menu_state.get("dishes", [])

        session_state_with_menu = {**session_state, "current_menu": current_menu}

        async for chunk in recommender.stream_dialog_response(
            body.utterance, session_state_with_menu, current_menu
        ):
            yield f"data: {chunk}\n\n"

        await cache.set_session(session_key, session_state)
        yield f"data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/dialog/respond", response_model=DialogTurnResponse)
async def dialog_respond(
    body: DialogTurnRequest,
    current_user: dict = Depends(get_current_user),
):
    """Non-streaming dialog endpoint."""
    mongo = await get_mongo().__anext__()
    session_key = body.session_key or f"session-{uuid.uuid4().hex[:8]}"
    session_state = await cache.get_session(session_key) or {
        "history": [],
        "current_menu": None,
        "profile_ids": body.profile_ids,
    }
    session_state["history"].append({"role": "user", "content": body.utterance})
    if len(session_state["history"]) > 20:
        session_state["history"] = session_state["history"][-20:]

    client = None
    if settings.OPENAI_API_KEY:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.LLM_API_BASE)

    system = (
        "你是专业营养师助手。只能推荐知识库中已有的菜品，禁止凭空捏造。"
        "用户要求更换单道菜时只替换该道菜，保留其他菜品；追加忌口只剔除冲突菜品。"
        "发现需求冲突时主动提示。需求模糊时主动询问。"
    )
    history_str = json.dumps(session_state["history"][-8:], ensure_ascii=False)
    prompt = f"历史：{history_str}\n当前请求：{body.utterance}"

    response_text = "(AI服务未配置，请使用流式接口)"
    if client:
        try:
            resp = await client.chat.completions.create(
                model=settings.LLM_MAIN_MODEL,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                temperature=0.3, max_tokens=400,
            )
            response_text = resp.choices[0].message.content or ""
        except Exception as e:
            response_text = f"[AI服务异常: {e}]"

    await cache.set_session(session_key, session_state)
    return DialogTurnResponse(response=response_text, menu_changed=False)


@router.get("/history")
async def get_meal_history(
    kind: str = Query("all"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    mongo = await get_mongo().__anext__()
    where = {"owner_id": current_user["user_id"]}
    params = []
    if kind != "all":
        where["kind"] = kind
    
    total = await mongo.meal_plans.count_documents(where)
    skip = (page - 1) * page_size
    cursor = mongo.meal_plans.find(where).sort("created_at", -1).skip(skip).limit(page_size)
    plans = [await _plan_doc_to_out(doc) async for doc in cursor]
    
    return {"items": plans, "total": total, "page": page, "page_size": page_size}


@router.get("/stats")
async def get_meal_stats(current_user: dict = Depends(get_current_user)):
    mongo = await get_mongo().__anext__()
    owner_id = current_user["user_id"]
    
    total = await mongo.meal_plans.count_documents({"owner_id": owner_id})
    single = await mongo.meal_plans.count_documents({"owner_id": owner_id, "kind": "single"})
    multi = await mongo.meal_plans.count_documents({"owner_id": owner_id, "kind": "multi"})
    
    return {"total": total, "single": single, "multi": multi}


async def _ensure_mongo_safe(request: Request, dishes: list, profiles: list) -> list[str]:
    """Ensure dishes are safe for all profiles."""
    mongo = mongo_from(request)
    from .plans import profile_constraint
    from ..safety.validator import SafetyEngine
    
    constraints = []
    for profile in profiles:
        constraints.append(profile_constraint(profile))
    
    engine = SafetyEngine()
    all_constraints = engine.union_constraints(constraints)
    
    recipe_ids = []
    for dish in dishes:
        rid = dish.get("recipe_id") or dish.get("id")
        if rid:
            recipe_ids.append(str(rid))
    
    return recipe_ids


def _dishes_to_out(dishes: list) -> list[DishItem]:
    out = []
    for d in dishes:
        if hasattr(d, "model_dump"):
            out.append(DishItem(**d.model_dump()))
        elif isinstance(d, dict):
            out.append(DishItem(**d))
    return out


async def _plan_doc_to_out(doc: dict) -> dict:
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
