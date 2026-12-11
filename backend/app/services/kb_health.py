"""知识库健康巡检规则引擎。

定时 + 手动触发，对知识库做 5 条规则检查，产生的预警持久化到
`kb_alerts` 集合并写入审计日志（audit_logs），管理员侧边栏读取展示。

规则（rule_id）：
- vector_consistency : 向量库与文档库不一致（如 Milvus 集合丢失/行数远少于文档数）
- parse_quality      : 页码解析质量差（page=0 占比过高，溯源能力受损）
- disabled_ratio     : 禁用文档比例过高
- ingest_stall       : 入库停滞（长期没有新文档）
- error_logs_24h     : 近 24 小时审计日志中出现 error 级别事件

所有告警都是"只读检测"，不修改任何业务数据——修改类操作（质检采纳等）
由管理员在 Copilot 对话中显式确认后再执行，并写审计日志。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from ..routers.runtime_common import utcnow

logger = logging.getLogger(__name__)

MILVUS_KNOWLEDGE_COLLECTION = "knowledge_embeddings"

_LEVEL_ORDER = {"info": 0, "warning": 1, "critical": 2}


def _as_utc(value: Any) -> datetime | None:
    """统一时区：Motor 读回的 datetime 是 naive（UTC），utcnow() 是 aware，
    直接相减会抛 TypeError（R4 曾因此每轮静默失败）。"""
    if not isinstance(value, datetime):
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

# 触发阈值
PAGE_COVERAGE_THRESHOLD = 0.5       # 带页标记的文档占比低于 50% 提示（引用给不出页码）
DISABLED_RATIO_THRESHOLD = 0.10     # 禁用文档占比超过 10% 预警
INGEST_STALL_DAYS = 14              # 超过 14 天没有新文档预警
ROW_RATIO_THRESHOLD = 0.5           # 向量行数低于启用文档数的 50% 视为不一致


async def run_health_checks(mongo: Any) -> dict[str, Any]:
    """执行全部规则检查，返回结果并持久化新预警。"""
    alerts: list[dict[str, Any]] = []

    # ---------- R1 向量一致性 ----------
    try:
        enabled_docs = await mongo.knowledge_documents.count_documents({"enabled": True})
        rows = await _milvus_row_count()
        if rows is None:
            alerts.append(_alert(
                "vector_consistency", "critical",
                "向量集合缺失，知识检索已不可用",
                f"Milvus 中找不到集合 {MILVUS_KNOWLEDGE_COLLECTION}，而文档库有 {enabled_docs} 篇启用文档。"
                "问答引用与智能出题将全部降级。启动自愈会自动重建；也可手动执行 "
                "scripts/vector_store_doctor.py（增量补齐约 1-2 分钟）。",
                {"enabled_docs": enabled_docs, "vector_rows": 0},
            ))
        elif rows < max(1, int(enabled_docs * ROW_RATIO_THRESHOLD)):
            alerts.append(_alert(
                "vector_consistency", "warning",
                "向量行数显著少于文档数，检索可能退化",
                f"向量集合 {rows} 行，启用文档 {enabled_docs} 篇。可能存在未向量化文档或部分数据丢失。",
                {"enabled_docs": enabled_docs, "vector_rows": rows},
            ))
    except Exception as exc:
        logger.warning("R1 向量一致性检查失败（跳过）: %s", exc)

    # ---------- R2 页码可溯源率 ----------
    # 判据看"内容里有没有页标记"，而不是文档的 page 字段：
    # page 是块级页码的来源，文档级 page 恒为 0 是正常的（块页码由分隔符给出）。
    try:
        total = await mongo.knowledge_documents.count_documents({"enabled": True})
        with_pages = await mongo.knowledge_documents.count_documents(
            {"enabled": True, "content": {"$regex": "--- 第[0-9]+页 ---"}}
        )
        if total and with_pages / total < PAGE_COVERAGE_THRESHOLD:
            alerts.append(_alert(
                "parse_quality", "info",
                "部分资料没有页码，引用无法定位到页",
                f"{with_pages}/{total} 篇文档带页标记（其余为导入的考点文本，本身无页概念）。"
                "PDF 上传的资料会按页自动标注；如需补页码，可用解析模板重新解析原文件。",
                {"with_pages": with_pages, "total": total,
                 "ratio": round(with_pages / total, 2)},
            ))
    except Exception as exc:
        logger.warning("R2 页码可溯源率检查失败（跳过）: %s", exc)

    # ---------- R3 禁用比例 ----------
    try:
        total_all = await mongo.knowledge_documents.count_documents({})
        disabled = await mongo.knowledge_documents.count_documents({"enabled": False})
        if total_all and disabled / total_all >= DISABLED_RATIO_THRESHOLD:
            alerts.append(_alert(
                "disabled_ratio", "warning",
                "禁用文档比例过高",
                f"{disabled}/{total_all} 篇文档处于禁用状态（{round(disabled / total_all * 100)}%）。"
                "如为误操作请到知识库管理页恢复。",
                {"disabled": disabled, "total": total_all},
            ))
    except Exception as exc:
        logger.warning("R3 禁用比例检查失败（跳过）: %s", exc)

    # ---------- R4 入库停滞 ----------
    try:
        latest = await mongo.knowledge_documents.find_one(
            {}, sort=[("created_at", -1)], projection={"created_at": 1}
        )
        if latest and latest.get("created_at"):
            last_ingest = _as_utc(latest["created_at"])
            age_days = (utcnow() - last_ingest).days if last_ingest else 0
            if age_days >= INGEST_STALL_DAYS:
                alerts.append(_alert(
                    "ingest_stall", "info",
                    f"知识库已 {age_days} 天没有新文档入库",
                    "长期不更新会导致回答时效性下降。如有新讲义 / 真题，请到知识库管理页上传。",
                    {"last_ingest_at": str(latest["created_at"]), "age_days": age_days},
                ))
    except Exception as exc:
        logger.warning("R4 入库停滞检查失败（跳过）: %s", exc)

    # ---------- R5 近 24h 错误日志 ----------
    try:
        since = utcnow() - timedelta(hours=24)
        errors = await mongo.audit_logs.count_documents({"level": "error", "created_at": {"$gte": since}})
        if errors > 0:
            alerts.append(_alert(
                "error_logs_24h", "warning",
                f"近 24 小时出现 {errors} 条 error 级审计事件",
                "请到日志审计页按级别筛选 error 查看详情，判断是否需要处理。",
                {"count": errors},
            ))
    except Exception as exc:
        logger.warning("R5 错误日志检查失败（跳过）: %s", exc)

    # ---------- 持久化：kb_alerts 去重 + audit_logs 留痕 ----------
    stored: list[dict[str, Any]] = []
    for alert in alerts:
        stored.append(await _persist_alert(mongo, alert))

    now = utcnow()
    return {
        "checked_at": str(now),
        "overall": _overall_level(alerts),
        "checked_rules": 5,
        "alerts": stored,
        "new_alerts": sum(1 for a in stored if a.get("is_new")),
    }


def _alert(rule_id: str, level: str, title: str, detail: str, data: dict) -> dict[str, Any]:
    return {"rule_id": rule_id, "level": level, "title": title, "detail": detail, "data": data}


def _overall_level(alerts: list[dict[str, Any]]) -> str:
    levels = {a["level"] for a in alerts}
    if "critical" in levels:
        return "critical"
    if "warning" in levels:
        return "warning"
    if "info" in levels:
        return "info"
    return "healthy"


async def _milvus_row_count() -> int | None:
    """返回向量集合行数；集合不存在返回 None；Milvus 不可用抛异常由调用方跳过。

    底层实现与自愈模块共用一份，避免"巡检看到的行数"和"修复逻辑看到的"口径不一致。
    """
    from .vector_store import row_count

    return await row_count(MILVUS_KNOWLEDGE_COLLECTION)


async def _persist_alert(mongo: Any, alert: dict[str, Any]) -> dict[str, Any]:
    """同规则已有 open 预警则更新计数与时间，否则新建；每次运行写一条审计日志。"""
    now = utcnow()
    coll = mongo.named("kb_alerts")
    existing = await coll.find_one({"rule_id": alert["rule_id"], "status": "open"})

    is_new = existing is None
    escalated = False
    if existing:
        # 级别升级（warning→critical）时视为值得再次留痕的事件
        escalated = _LEVEL_ORDER.get(alert["level"], 0) > _LEVEL_ORDER.get(existing.get("level", "info"), 0)
        await coll.update_one(
            {"id": existing["id"]},
            {"$set": {"title": alert["title"],
                      "detail": alert["detail"], "data": alert["data"],
                      "level": alert["level"], "last_seen_at": now},
             "$inc": {"seen_count": 1}},
        )
        stored = {**alert, "id": existing["id"], "is_new": False,
                  "seen_count": existing.get("seen_count", 1) + 1}
    else:
        doc = {
            "id": f"alert-{now.strftime('%Y%m%d%H%M%S')}-{alert['rule_id']}",
            "rule_id": alert["rule_id"],
            "level": alert["level"],
            "title": alert["title"],
            "detail": alert["detail"],
            "data": alert["data"],
            "status": "open",
            "seen_count": 1,
            "first_seen_at": now,
            "last_seen_at": now,
            "ack_at": None,
            "ack_by": "",
        }
        await coll.insert_one(doc)
        stored = {**alert, "id": doc["id"], "is_new": True, "seen_count": 1}

    # 审计留痕（日志闭环要求）：只在首次出现或级别升级时写，避免每日巡检刷屏
    if is_new or escalated:
        await mongo.audit_logs.insert_one({
            "id": f"{now.strftime('%Y%m%d%H%M%S')}-{alert['rule_id']}",
            "actor_id": "system",
            "level": {"critical": "error", "warning": "warning", "info": "info"}.get(alert["level"], "info"),
            "category": "kb_health",
            "message": f"[知识库预警] {alert['title']}" + ("（级别升级）" if escalated else ""),
            "detail": alert["detail"],
            "created_at": now,
        })
    return stored


async def acknowledge_alert(mongo: Any, alert_id: str, admin: dict) -> dict[str, Any] | None:
    """管理员确认（忽略）预警：状态改为 ack，写审计日志。"""
    now = utcnow()
    coll = mongo.named("kb_alerts")
    doc = await coll.find_one({"id": alert_id})
    if not doc:
        return None
    await coll.update_one(
        {"id": alert_id},
        {"$set": {"status": "ack", "ack_at": now, "ack_by": admin.get("user_id", "")}},
    )
    await mongo.audit_logs.insert_one({
        "id": f"{now.strftime('%Y%m%d%H%M%S')}-ack",
        "actor_id": admin.get("user_id", ""),
        "level": "info",
        "category": "kb_health",
        "message": f"[知识库预警] 管理员已确认预警: {doc.get('title', alert_id)}",
        "detail": "",
        "created_at": now,
    })
    return {**doc, "status": "ack", "ack_at": str(now)}
