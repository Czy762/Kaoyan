"""管理员 Copilot 路由（P1 巡检预警 + P2 对话入口）。

- POST /api/admin/kb-health/run       手动触发巡检（"立即体检"按钮）
- POST /api/admin/kb-health/vector-audit   向量库体检（只读，差异明细）
- POST /api/admin/kb-health/vector-repair  后台自愈（GET 同路径查进度）
- GET  /api/admin/kb-alerts           预警列表
- POST /api/admin/kb-alerts/{id}/ack  确认（忽略）预警
- POST /api/admin/copilot/chat        Copilot 对话：规则路由意图 → 实时取数 → LLM 生成

对话的意图路由是规则匹配（关键词命中即路由），数据全部实时查询，
LLM 只负责把结构化数据组织成人话——禁止模型编造数字。
纯问答不写审计日志（无副作用）；预警确认等操作在各自端点内留痕。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request

from ..core.config import settings
from .auth import require_admin
from .runtime_common import mongo_from, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["管理助手"])


@router.post("/kb-health/run")
async def run_kb_health(
    request: Request,
    _admin: dict = Depends(require_admin),
):
    """立即体检：跑全部规则，持久化预警并写审计日志。"""
    from ..services.kb_health import run_health_checks

    mongo = mongo_from(request)
    try:
        result = await run_health_checks(mongo)
    except Exception as exc:
        logger.exception("知识库巡检失败")
        raise HTTPException(status_code=502, detail=f"巡检失败: {exc}") from exc
    return result


@router.post("/kb-health/vector-audit")
async def audit_vector_store(
    request: Request,
    _admin: dict = Depends(require_admin),
):
    """向量库体检（只读）：对比 MongoDB 期望块数与 Milvus 实际块数。"""
    from ..services.vector_store import audit

    try:
        return await audit(mongo_from(request))
    except Exception as exc:
        logger.warning("向量库体检失败: %s", exc)
        raise HTTPException(status_code=502, detail=f"向量库体检失败: {exc}") from exc


@router.post("/kb-health/vector-repair")
async def repair_vector_store(
    request: Request,
    force: bool = Query(False, description="true=删除集合并全量重建（最后手段）"),
    _admin: dict = Depends(require_admin),
):
    """手动触发向量库自愈：后台执行，立即返回；进度用 GET 同路径轮询。"""
    import asyncio as _asyncio

    from ..services.vector_store import audit_and_heal_if_needed, heal_status

    running = getattr(request.app.state, "vector_repair_task", None)
    if running and not running.done():
        raise HTTPException(status_code=409, detail="向量库修复任务已在执行")

    mongo = mongo_from(request)
    admin = _admin or {}

    async def _run() -> None:
        try:
            result = await audit_and_heal_if_needed(mongo, reason="admin", force_rebuild=force)
            await mongo.audit_logs.insert_one({
                "id": f"{utcnow().strftime('%Y%m%d%H%M%S')}-vector-repair",
                "actor_id": admin.get("id", "admin"),
                "level": "info",
                "category": "kb_health",
                "message": f"[向量库自愈] {result.get('action')}",
                "detail": str(result.get("heal") or result.get("audit")),
                "created_at": utcnow(),
            })
        except Exception as exc:
            logger.exception("向量库自愈失败")
            await mongo.audit_logs.insert_one({
                "id": f"{utcnow().strftime('%Y%m%d%H%M%S')}-vector-repair",
                "actor_id": "system",
                "level": "error",
                "category": "kb_health",
                "message": "[向量库自愈] 失败",
                "detail": str(exc),
                "created_at": utcnow(),
            })

    request.app.state.vector_repair_task = _asyncio.create_task(_run())
    return {"started": True, "force": force, "status": heal_status()}


@router.get("/kb-health/vector-repair")
async def vector_repair_status(
    _admin: dict = Depends(require_admin),
):
    """自愈任务进度（state=running/done/idle）。"""
    from ..services.vector_store import heal_status

    return heal_status()


@router.get("/kb-alerts")
async def list_kb_alerts(
    request: Request,
    status: str = Query("open", description="open=未处理, ack=已确认, all=全部"),
    limit: int = Query(50, ge=1, le=200),
    _admin: dict = Depends(require_admin),
):
    """预警列表（供侧边栏红点与列表展示）。"""
    mongo = mongo_from(request)
    where: dict = {}
    if status in ("open", "ack"):
        where["status"] = status
    cursor = mongo.named("kb_alerts").find(where).sort("last_seen_at", -1).limit(limit)
    alerts = []
    async for doc in cursor:
        alerts.append({
            "id": doc.get("id", ""),
            "rule_id": doc.get("rule_id", ""),
            "level": doc.get("level", "info"),
            "title": doc.get("title", ""),
            "detail": doc.get("detail", ""),
            "data": doc.get("data", {}),
            "status": doc.get("status", "open"),
            "seen_count": doc.get("seen_count", 1),
            "first_seen_at": str(doc.get("first_seen_at", "")),
            "last_seen_at": str(doc.get("last_seen_at", "")),
        })
    open_count = await mongo.named("kb_alerts").count_documents({"status": "open"})
    return {"items": alerts, "total": len(alerts), "open_count": open_count}


@router.post("/kb-alerts/{alert_id}/ack")
async def ack_kb_alert(
    alert_id: str,
    request: Request,
    admin: dict = Depends(require_admin),
):
    """确认（忽略）预警：写审计日志后状态置为 ack。"""
    from ..services.kb_health import acknowledge_alert

    mongo = mongo_from(request)
    result = await acknowledge_alert(mongo, alert_id, admin)
    if result is None:
        raise HTTPException(status_code=404, detail="预警不存在")
    return {"ok": True, "alert": {"id": result["id"], "status": result["status"]}}


# ==================== P2：Copilot 对话 ====================

_INTENT_KEYWORDS = {
    "kb-health": ("健康", "体检", "预警", "向量", "状态", "有什么问题", "正常吗"),
    "log-analyst": ("日志", "审计", "错误", "异常操作", "谁在", "删了", "改了"),
    "ops-qa": ("统计", "多少", "数量", "新增", "活跃", "趋势", "用户数", "文档数",
               "占比", "对话数", "提问", "增长", "最近"),
}


def _detect_intent(message: str) -> str:
    for intent, keywords in _INTENT_KEYWORDS.items():
        if any(k in message for k in keywords):
            return intent
    return "general"


async def _gather_ops_data(mongo) -> dict:
    """运营概览数据（供 ops-qa / general 意图）。"""
    from datetime import timedelta

    now = utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = now - timedelta(days=7)
    docs_by_category = {}
    cat_cursor = await mongo.knowledge_documents.aggregate(
        [{"$group": {"_id": "$category", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]
    )
    async for row in cat_cursor:
        docs_by_category[row["_id"] or "未分类"] = row["n"]
    return {
        "用户总数": await mongo.users.count_documents({}),
        "启用文档数": await mongo.knowledge_documents.count_documents({"enabled": True}),
        "文档分类分布": docs_by_category,
        "今日新增文档": await mongo.knowledge_documents.count_documents({"created_at": {"$gte": today_start}}),
        "近7天新增文档": await mongo.knowledge_documents.count_documents({"created_at": {"$gte": week_ago}}),
        "今日新增用户": await mongo.users.count_documents({"created_at": {"$gte": today_start}}),
        "题目本条目总数": await mongo.wrong_answers.count_documents({}),
    }


async def _gather_log_data(mongo) -> dict:
    """审计日志近 24h 概览（供 log-analyst 意图）。"""
    from datetime import timedelta

    since = utcnow() - timedelta(hours=24)
    by_level: dict[str, int] = {}
    lvl_cursor = await mongo.audit_logs.aggregate(
        [{"$match": {"created_at": {"$gte": since}}},
         {"$group": {"_id": "$level", "n": {"$sum": 1}}}]
    )
    async for row in lvl_cursor:
        by_level[row["_id"] or "unknown"] = row["n"]
    by_category: dict[str, int] = {}
    cat_cursor = await mongo.audit_logs.aggregate(
        [{"$match": {"created_at": {"$gte": since}}},
         {"$group": {"_id": "$category", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}, {"$limit": 6}]
    )
    async for row in cat_cursor:
        by_category[row["_id"] or "unknown"] = row["n"]
    recent = []
    cursor = mongo.audit_logs.find(
        {"created_at": {"$gte": since}, "level": {"$ne": "info"}}
    ).sort("created_at", -1).limit(8)
    async for doc in cursor:
        recent.append({
            "时间": str(doc.get("created_at", ""))[:19],
            "级别": doc.get("level", ""),
            "类别": doc.get("category", ""),
            "内容": (doc.get("message", "") or "")[:80],
        })
    return {"近24h按级别": by_level, "近24h按类别Top6": by_category, "最近的异常条目": recent}


async def _gather_health_data(mongo) -> dict:
    from ..services.kb_health import run_health_checks

    result = await run_health_checks(mongo)
    return {
        "整体状态": result["overall"],
        "预警列表": [
            {"级别": a["level"], "标题": a["title"], "详情": a["detail"],
             "出现次数": a.get("seen_count", 1)}
            for a in result["alerts"]
        ],
    }


async def _gather_intent_data(mongo, intent: str) -> dict:
    if intent == "kb-health":
        return await _gather_health_data(mongo)
    if intent == "kb-audit":
        return await _gather_kb_audit_data(mongo)
    if intent == "log-analyst":
        return await _gather_log_data(mongo)
    if intent == "ops-qa":
        return await _gather_ops_data(mongo)
    # general：预警 + 运营概览
    data = await _gather_ops_data(mongo)
    data["当前预警"] = {
        "open数": await mongo.named("kb_alerts").count_documents({"status": "open"}),
        "列表": [
            {"级别": a["level"], "标题": a["title"]}
            async for a in mongo.named("kb_alerts").find({"status": "open"}).limit(5)
        ],
    }
    return data


_COPilot_SYSTEM_PROMPT = (
    "你是考研智学助手的管理员 Copilot，服务于后台管理员。"
    "规则：1) 只回答与管理后台运营相关的问题，无关问题礼貌说明范围；"
    "2) 严格基于『实时数据』回答，禁止编造任何数字或事实，数据里没有的就如实说没有；"
    "3) 回答用简体中文，简洁分点，先给结论再给细节；"
    "4) 如果数据显示有异常（如向量库不一致），直接指出影响和建议的处理方式。"
)


@router.post("/copilot/chat")
async def copilot_chat(
    request: Request,
    body: dict = Body(...),
    admin: dict = Depends(require_admin),
):
    """管理员 Copilot 对话：规则路由意图 → 实时取数 → LLM 生成回答。"""
    message = str(body.get("message", "")).strip()
    if not message:
        raise HTTPException(status_code=422, detail="message is required")
    history = body.get("history") or []
    if not isinstance(history, list):
        history = []

    services = services_from(request)
    client = getattr(services, "model_client", None)
    if client is None:
        raise HTTPException(status_code=502, detail="LLM 客户端不可用")

    mongo = mongo_from(request)
    intent = _detect_intent(message)
    try:
        data = await _gather_intent_data(mongo, intent)
    except Exception as exc:
        logger.warning("Copilot 取数失败 (%s): %s", intent, exc)
        data = {"错误": "实时数据获取失败，请稍后重试"}

    from ..multimodal.models import ChatMessage

    history_msgs = [
        ChatMessage(role="user" if h.get("role") == "user" else "assistant",
                    content=str(h.get("text", ""))[:500])
        for h in history[-6:] if h.get("text")
    ]
    messages = [
        ChatMessage(role="system", content=_COPilot_SYSTEM_PROMPT),
        *history_msgs,
        ChatMessage(role="user", content=(
            f"管理员的问题：{message}\n\n"
            f"实时数据（JSON，可能只包含与意图相关的部分）：\n"
            f"{json.dumps(data, ensure_ascii=False, default=str)[:6000]}"
        )),
    ]

    tokens = []
    try:
        async for token in client.stream_text(messages, temperature=0.3):
            tokens.append(token)
    except Exception as exc:
        logger.warning("Copilot LLM 调用失败: %s", exc)
        raise HTTPException(status_code=502, detail="助手服务暂时不可用，请稍后重试") from exc

    answer = "".join(tokens).strip() or "（助手未返回内容，请稍后重试）"
    return {"answer": answer, "intent": intent}


# ==================== P3：质检智能体 ====================

@router.post("/kb-quality/audit")
async def run_kb_quality_audit(
    request: Request,
    _admin: dict = Depends(require_admin),
):
    """全库质检：轻量聚合 + Milvus 扫描，报告落库并写审计汇总。"""
    from ..services.kb_quality import run_full_audit

    services = services_from(request)
    mc = _milvus_client(services)
    mongo = mongo_from(request)
    try:
        summary = await run_full_audit(mongo, mc=mc)
    except Exception as exc:
        logger.exception("全库质检失败")
        raise HTTPException(status_code=502, detail=f"质检失败: {exc}") from exc
    return summary


@router.get("/kb-quality/reports")
async def list_kb_quality_reports(
    request: Request,
    level: str = Query("", description="按级别过滤：critical/warning/info/clean"),
    limit: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    """质检报告列表（Copilot 与前端共用）。"""
    mongo = mongo_from(request)
    where: dict = {}
    if level:
        where["level"] = level
    cursor = mongo.named("kb_quality_reports").find(where).sort("updated_at", -1).limit(limit)
    items = []
    async for doc in cursor:
        items.append({
            "document_id": doc.get("document_id", ""),
            "guide_name": doc.get("guide_name", ""),
            "category": doc.get("category", ""),
            "chunk_count": doc.get("chunk_count"),
            "content_len": doc.get("content_len"),
            "level": doc.get("level", "clean"),
            "checks": doc.get("checks", []),
            "updated_at": str(doc.get("updated_at", "")),
        })
    return {"items": items, "total": len(items)}


def _milvus_client(services) -> Any:
    """复用基础设施 Milvus 连接创建一个轻量客户端（质检专用，超时短）。"""
    try:
        from pymilvus import MilvusClient

        return MilvusClient(uri=settings.MILVUS_URI, timeout=15)
    except Exception as exc:
        logger.warning("Milvus 质检客户端创建失败: %s", exc)
        return None


# kb-audit 意图关键词
_INTENT_KEYWORDS["kb-audit"] = ("质检", "质量", "重复", "切分", "分类建议", "体检报告")


async def _gather_kb_audit_data(mongo) -> dict:
    from ..services.kb_quality import run_full_audit  # noqa: F401 - 不在此触发全库体检

    latest = await mongo.audit_logs.find_one({"category": "kb_quality"}, sort=[("created_at", -1)])
    worst = []
    cursor = mongo.named("kb_quality_reports").find({"level": {"$ne": "clean"}}).sort("updated_at", -1).limit(6)
    async for doc in cursor:
        worst.append({
            "资料": doc.get("guide_name", ""),
            "级别": doc.get("level", ""),
            "问题": [c.get("detail", "") for c in doc.get("checks", [])][:3],
        })
    open_audits = await mongo.named("kb_quality_reports").count_documents({"level": {"$ne": "clean"}})
    return {
        "上次全库体检": {
            "时间": str(latest.get("created_at", ""))[:19] if latest else "尚未体检",
            "摘要": (latest.get("message", "") or "")[:120] if latest else "",
        },
        "有问题的文档数": open_audits,
        "问题样例": worst,
        "提示": "没有质检报告时，请先让管理员点「立即体检」或在知识库管理页触发全库质检",
    }
