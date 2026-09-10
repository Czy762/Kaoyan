"""Admin router: user management, global profile access, audit logs, compliance, performance."""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Query
from datetime import datetime, timedelta, timezone
import json
import logging
import uuid

from ..core.config import settings
from ..core.mongo_db import get_mongo
from ..core.security import get_password_hash
from ..schemas import (
    UserAdminOut, FreezeUserRequest, ResetPasswordRequest,
    AuditLogFilter, AuditLogResponse, AuditLogEntry,
    ProfileOut, PerformanceMetrics, UserInfoOut,
)
from .auth import require_admin
from .runtime_common import mongo_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["管理员"])


@router.get("/users", response_model=dict)
async def list_users(
    role: str = Query(""),
    keyword: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    where: dict = {}
    params = []
    if role:
        where["role"] = role
    if keyword:
        where["$or"] = [
            {"username": {"$regex": keyword, "$options": "i"}},
            {"display_name": {"$regex": keyword, "$options": "i"}},
        ]
    
    total = await mongo.users.count_documents(where)
    skip = (page - 1) * page_size
    cursor = mongo.users.find(where).sort("created_at", -1).skip(skip).limit(page_size)
    users = [await _user_doc_to_out(doc) async for doc in cursor]
    
    return {"items": users, "total": total, "page": page, "page_size": page_size}


@router.post("/users/freeze/{user_id}")
async def freeze_user(
    user_id: str,
    body: FreezeUserRequest,
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    await mongo.users.update_one(
        {"id": user_id},
        {"$set": {"frozen": int(body.frozen), "updated_at": utcnow()}}
    )
    await _log_audit(_admin, "warning" if body.frozen else "info", "user_freeze", 
                     f"用户{'冻结' if body.frozen else '解冻'}: {user_id}", 
                     json.dumps({"user_id": user_id, "frozen": body.frozen}))
    return {"ok": True}


@router.post("/users/reset-password/{user_id}")
async def reset_password(
    user_id: str,
    body: ResetPasswordRequest,
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    h = get_password_hash(body.password)
    await mongo.users.update_one(
        {"id": user_id},
        {"$set": {"password_hash": h, "updated_at": utcnow()}}
    )
    await _log_audit(_admin, "info", "admin_action", f"管理员重置用户密码: {user_id}", "")
    return {"ok": True}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    await mongo.users.delete_one({"id": user_id})
    await _log_audit(_admin, "error", "admin_action", f"管理员删除用户: {user_id}", "")
    return {"ok": True}


@router.get("/profiles", response_model=dict)
async def list_all_profiles(
    owner_id: str = Query(""),
    keyword: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    where: dict = {}
    if owner_id:
        where["owner_id"] = owner_id
    if keyword:
        where["$or"] = [
            {"name": {"$regex": keyword, "$options": "i"}},
            {"owner_id": {"$regex": keyword, "$options": "i"}},
        ]
    
    total = await mongo.profiles.count_documents(where)
    skip = (page - 1) * page_size
    cursor = mongo.profiles.find(where).sort("updated_at", -1).skip(skip).limit(page_size)
    profiles = [await _profile_doc_to_out(doc) async for doc in cursor]
    
    return {"items": profiles, "total": total, "page": page, "page_size": page_size}


@router.post("/profiles/import")
async def import_profiles(body: dict, _admin: dict = Depends(require_admin)):
    mongo = await get_mongo().__anext__()
    profiles = body.get("profiles", [])
    count = 0
    for p in profiles:
        pid = p.get("id", f"profile-{uuid.uuid4().hex[:8]}")
        # Check if exists
        existing = await mongo.profiles.find_one({"id": pid})
        if existing:
            await mongo.profiles.update_one({"id": pid}, {"$set": {**p, "updated_at": utcnow()}})
        else:
            p["id"] = pid
            p["created_at"] = utcnow()
            p["updated_at"] = utcnow()
            await mongo.profiles.insert_one(p)
        count += 1
    await _log_audit(_admin, "info", "admin_action", f"批量导入{count}个用户档案", "")
    return {"ok": True, "count": count}


@router.delete("/profiles/{profile_id}")
async def delete_profile(
    profile_id: str,
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    await mongo.profiles.delete_one({"id": profile_id})
    return {"ok": True}


@router.get("/audit-logs", response_model=AuditLogResponse)
async def list_audit_logs(
    level: str = Query(""),
    category: str = Query(""),
    actor_id: str = Query(""),
    start_time: str = Query(""),
    end_time: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    where: dict = {}
    params = []
    if level:
        where["level"] = level
    if category:
        where["category"] = category
    if actor_id:
        where["actor_id"] = actor_id
    if start_time:
        where["created_at"] = where.get("created_at", {})
        where["created_at"]["$gte"] = start_time
    if end_time:
        where["created_at"] = where.get("created_at", {})
        where["created_at"]["$lte"] = end_time
    
    total = await mongo.audit_logs.count_documents(where)
    skip = (page - 1) * page_size
    cursor = mongo.audit_logs.find(where).sort("id", -1).skip(skip).limit(page_size)
    logs = [await _audit_doc_to_out(doc) async for doc in cursor]
    
    return AuditLogResponse(items=logs, total=total, page=page, page_size=page_size)


@router.get("/performance/metrics", response_model=PerformanceMetrics)
async def get_performance_metrics(_admin: dict = Depends(require_admin)):
    mongo = await get_mongo().__anext__()
    
    total_users = await mongo.users.count_documents({"role": "user"})
    try:
        total_knowledge_docs = await mongo.knowledge_documents.count_documents({})
    except Exception:
        total_knowledge_docs = 0
    try:
        total_conversations = await mongo.conversations.count_documents({})
    except Exception:
        total_conversations = 0
    
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    
    # Sessions stats
    sessions_today = await mongo.sessions_log.count_documents({"created_at": {"$gte": day_ago}})
    
    # Violations
    violations = await mongo.audit_logs.count_documents({
        "level": "warning",
        "category": "violation_intercept",
        "created_at": {"$gte": day_ago}
    })
    
    return PerformanceMetrics(
        total_users=total_users,
        total_knowledge_docs=total_knowledge_docs,
        total_conversations=total_conversations,
        avg_latency_ms=0,
        p95_latency_ms=0,
        latency_over_5s_pct=0,
        violation_count_24h=violations,
        active_sessions_24h=sessions_today,
    )


@router.get("/meal-plans/{plan_id}/check-compliance")
async def check_plan_compliance(
    plan_id: str,
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    plan = await mongo.meal_plans.find_one({"id": plan_id})
    if not plan:
        raise HTTPException(status_code=404, detail="plan not found")
    
    # Simple compliance check
    dishes = plan.get("dishes", [])
    blacklist = plan.get("blacklist_applied", [])
    issues = []
    for dish in dishes:
        for allergen in blacklist:
            if allergen.lower() in str(dish.get("ingredients", [])).lower():
                issues.append(f"菜品 {dish.get('name')} 含禁食成分: {allergen}")
    
    return {"plan_id": plan_id, "issues": issues, "compliant": len(issues) == 0}


@router.get("/conflict-cases")
async def get_conflict_cases(_admin: dict = Depends(require_admin)):
    mongo = await get_mongo().__anext__()
    # Find sessions with conflict keywords
    cursor = mongo.sessions_log.find(
        {"$or": [{"response": {"$regex": "矛盾"}}, {"response": {"$regex": "冲突"}}]}
    ).sort("id", -1).limit(50)
    cases = [await _audit_doc_to_out(doc) async for doc in cursor]
    return {"items": cases, "total": len(cases)}


async def _log_audit(admin: dict, level: str, category: str, message: str, detail: str):
    mongo = await get_mongo().__anext__()
    await mongo.audit_logs.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": admin["user_id"],
        "level": level,
        "category": category,
        "message": message,
        "detail": detail,
        "created_at": utcnow(),
    })


def _fmt_ts(value) -> Optional[str]:
    """把 Mongo Date / datetime / str / None 统一为 ISO 字符串。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


async def _user_doc_to_out(doc: dict) -> UserAdminOut:
    return UserAdminOut(
        id=doc["id"],
        username=doc["username"],
        role=doc["role"],
        display_name=doc.get("display_name"),
        frozen=bool(doc.get("frozen", False)),
        created_at=_fmt_ts(doc.get("created_at")),
    )


async def _profile_doc_to_out(doc: dict) -> ProfileOut:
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


async def _audit_doc_to_out(doc: dict) -> AuditLogEntry:
    return AuditLogEntry(
        id=doc.get("id"),
        actor_id=doc.get("actor_id"),
        level=doc.get("level"),
        category=doc.get("category"),
        message=doc.get("message"),
        detail=doc.get("detail"),
        created_at=doc.get("created_at"),
    )
