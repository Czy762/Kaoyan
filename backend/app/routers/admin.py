"""Admin router: user management, audit logs, performance metrics."""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Query
from datetime import datetime, timedelta, timezone
import json
import logging
import uuid

from ..core.mongo_db import get_mongo
from ..core.security import get_password_hash
from ..schemas import (
    UserAdminOut, FreezeUserRequest, ResetPasswordRequest,
    AuditLogFilter, AuditLogResponse, AuditLogEntry,
    PerformanceMetrics, UserInfoOut,
)
from .auth import require_admin
from ..services import password_reset as password_reset_service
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


# ---------- 忘记密码：重置申请处理 ----------


@router.get("/password-resets")
async def list_password_resets(
    status: str | None = Query(default=None, description="pending / issued / used / rejected"),
    limit: int = Query(default=50, ge=1, le=200),
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    return await password_reset_service.list_requests(mongo, status=status, limit=limit)


@router.post("/password-resets/{request_id}/issue")
async def issue_password_reset_code(
    request_id: str,
    _admin: dict = Depends(require_admin),
):
    """生成一次性重置码。明文只在这次响应里出现，之后库里只有哈希。"""
    mongo = await get_mongo().__anext__()
    try:
        result = await password_reset_service.issue_code(
            mongo, request_id=request_id, admin_id=_admin["user_id"]
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await _log_audit(
        _admin, "warning", "admin_action",
        f"发放密码重置码: {result['username']}",
        json.dumps({"request_id": request_id, "ttl_minutes": result["ttl_minutes"]}, ensure_ascii=False),
    )
    return result


@router.post("/password-resets/{request_id}/reject")
async def reject_password_reset(
    request_id: str,
    _admin: dict = Depends(require_admin),
):
    mongo = await get_mongo().__anext__()
    try:
        result = await password_reset_service.reject_request(
            mongo, request_id=request_id, admin_id=_admin["user_id"]
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await _log_audit(_admin, "info", "admin_action", f"驳回密码重置申请: {request_id}", "")
    return result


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


@router.get("/overview")
async def get_admin_overview(_admin: dict = Depends(require_admin)):
    """看板聚合数据：核心计数 + 全局提问方向分布 + 近 7 天提问趋势 + 今日动态（全部真实统计）。"""
    mongo = await get_mongo().__anext__()
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    total_users = await mongo.users.count_documents({"role": "user"})
    total_docs = await mongo.knowledge_documents.count_documents({})
    total_conversations = await mongo.conversations.count_documents({"deleted_at": None})

    # 知识库分类分布
    doc_dist: list[dict] = []
    async for d in mongo.knowledge_documents.aggregate([
        {"$group": {"_id": "$category", "n": {"$sum": 1}}},
        {"$sort": {"n": -1}},
    ]):
        doc_dist.append({"name": str(d["_id"] or "通用"), "value": d["n"]})

    # 提问方向分类（关键词规则，全局统计）
    _TOPIC_RULES = [
        ("政治", ("政治", "马原", "毛中特", "史纲", "思修", "时政", "肖秀荣")),
        ("英语", ("英语", "单词", "词汇", "语法", "长难句", "阅读", "作文", "翻译", "完形")),
        ("数学", ("数学", "高数", "高等数学", "线代", "线性代数", "概率", "极限", "导数", "积分", "泰勒", "矩阵")),
        ("专业课", ("专业课", "408", "数据结构", "操作系统", "计算机网络", "组成原理", "计组")),
        ("院校规划", ("学校", "院校", "择校", "报录比", "复试", "调剂", "分数线", "专业方向", "推荐学校", "考研方向")),
        ("复习方法", ("复习", "计划", "时间安排", "方法", "背书", "刷题", "资料", "怎么学", "如何")),
    ]

    def _classify(text: str) -> str:
        for name, kws in _TOPIC_RULES:
            if any(k in text for k in kws):
                return name
        return "其他"

    topic_count: dict[str, int] = {}
    total_questions = 0
    async for conv in mongo.conversations.find(
        {"messages": {"$exists": True}, "deleted_at": None}, {"messages": 1}
    ):
        for m in conv.get("messages", []):
            if m.get("role") != "user":
                continue
            total_questions += 1
            content = m.get("content")
            text = ""
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                text = "".join(str(p.get("text", "")) for p in content if isinstance(p, dict) and p.get("text"))
            topic = _classify(text[:200])
            topic_count[topic] = topic_count.get(topic, 0) + 1
    question_topic_dist = [{"name": k, "value": v} for k, v in topic_count.items()]

    # 近 7 天提问趋势（按天）
    days_start = (datetime.now(timezone.utc) - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
    daily: dict[str, int] = {}
    async for d in mongo.conversations.aggregate([
        {"$unwind": "$messages"},
        {"$match": {"messages.role": "user", "messages.created_at": {"$gte": days_start}}},
        {"$group": {"_id": {"$dateToString": {"format": "%m-%d", "date": "$messages.created_at"}}, "n": {"$sum": 1}}},
    ]):
        daily[str(d["_id"])] = d["n"]
    trend: list[dict] = []
    for i in range(6, -1, -1):
        day = (datetime.now(timezone.utc) - timedelta(days=i))
        key = day.strftime("%m-%d")
        trend.append({"date": key, "value": daily.get(key, 0)})

    today_conversations = await mongo.conversations.count_documents(
        {"created_at": {"$gte": today_start}, "deleted_at": None}
    )
    today_docs = await mongo.knowledge_documents.count_documents({"created_at": {"$gte": today_start}})
    today_questions = 0
    async for conv in mongo.conversations.find(
        {"messages.created_at": {"$gte": today_start}, "deleted_at": None}, {"messages": 1}
    ):
        for m in conv.get("messages", []):
            if m.get("role") != "user" or not m.get("created_at"):
                continue
            created = m["created_at"]
            if isinstance(created, datetime) and created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if created >= today_start:
                today_questions += 1

    return {
        "total_users": total_users,
        "total_docs": total_docs,
        "total_conversations": total_conversations,
        "total_questions": total_questions,
        "doc_dist": doc_dist,
        "question_topic_dist": question_topic_dist,
        "daily_trend": trend,
        "today": {
            "conversations": today_conversations,
            "questions": today_questions,
            "docs": today_docs,
        },
    }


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


async def _audit_doc_to_out(doc: dict) -> AuditLogEntry:
    return AuditLogEntry(
        id=doc.get("id"),
        actor_id=doc.get("actor_id"),
        level=doc.get("level"),
        category=doc.get("category"),
        message=doc.get("message"),
        detail=doc.get("detail"),
        created_at=_fmt_ts(doc.get("created_at")),
    )
