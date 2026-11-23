"""管理员 Copilot 路由（P1：知识库健康巡检与预警）。

- POST /api/admin/kb-health/run   手动触发巡检（管理员"立即体检"按钮）
- GET  /api/admin/kb-alerts       预警列表（status=open 只看未处理）
- POST /api/admin/kb-alerts/{id}/ack  确认（忽略）预警

P2 将在此文件扩展 Copilot 对话端点（意图路由到 kb-health / kb-audit / log-analyst / ops-qa）。
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .auth import require_admin
from .runtime_common import mongo_from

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
