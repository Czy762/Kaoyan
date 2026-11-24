"""知识库质检服务（P3：质检智能体）。

对入库文档做 5 项检查：内容体量 / 页码标记 / 向量化状态 / 疑似重复 / 分类建议。
- 单文档质检：上传入库后自动触发（fire-and-forget，不阻塞上传响应）
- 全库体检：管理员触发，一次聚合查询 + 一次 Milvus 扫描完成，结果存
  `kb_quality_reports` 并写审计日志汇总
- Copilot 对话的 kb-audit 意图读取质检报告组织回答

质检只产生报告与建议，不自动修改业务数据——采纳建议是管理员的显式操作，
该操作走知识库既有端点并被审计日志记录。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.config import settings
from ..routers.runtime_common import utcnow

logger = logging.getLogger(__name__)

MILVUS_KNOWLEDGE_COLLECTION = "knowledge_embeddings"

_LEVEL_ORDER = {"info": 0, "warning": 1, "critical": 2}

# 分类建议的关键词特征表（规则版，快且可解释；不引入 LLM 依赖）
_CATEGORY_HINTS: dict[str, tuple[str, ...]] = {
    "政治": ("马克思主义", "毛中特", "思想道德", "资本主义", "唯物", "辩证法", "自主创新", "中国特色社会主义"),
    "英语": ("完形", "阅读理解", "长难句", "完型", "翻译", "作文", "阅读 Part", "Text"),
    "数学": ("极限", "导数", "积分", "矩阵", "概率", "线性代数", "微分方程", "行列式", "级数"),
    "专业课": ("操作系统", "计算机网络", "数据结构", "组成原理", "408", "TCP", "进程", "哈希表", "二叉树"),
}


def _suggest_category(text: str) -> str | None:
    scores = {cat: sum(1 for kw in kws if kw.lower() in text) for cat, kws in _CATEGORY_HINTS.items()}
    best = max(scores.items(), key=lambda kv: kv[1])
    return best[0] if best[1] >= 2 else None


def _coll(mongo: Any, name: str) -> Any:
    """兼容两种 Mongo 封装：MongoRepositories（named 方法）与 MotorDatabase（下标）。

    knowledge.py 的上传钩子拿到的 mongo 来自 legacy get_mongo()（MotorDatabase），
    而 copilot 路由拿到的来自 services.mongo（MongoRepositories）。
    """
    # 注意不能用 hasattr 判断——MotorDatabase 的 __getattr__ 会把任意属性名
    # 都变成集合对象，hasattr 永远为 True。必须按类型精确判断。
    from ..infrastructure.mongo import MongoRepositories

    if isinstance(mongo, MongoRepositories):
        return mongo.named(name)
    return mongo[name]


def _worst_level(checks: list[dict[str, Any]]) -> str:
    level = "info"
    for c in checks:
        if _LEVEL_ORDER.get(c["level"], 0) > _LEVEL_ORDER.get(level, 0):
            level = c["level"]
    return level


async def inspect_document(
    mongo: Any,
    doc: dict[str, Any],
    *,
    chunk_count: int | None = None,
    mc: Any | None = None,
) -> dict[str, Any]:
    """对单个文档执行质检。chunk_count 已知时不再查 Milvus。"""
    doc_id = doc.get("document_id", "")
    guide = doc.get("guide_name", "")
    content = doc.get("content", "") or ""
    checks: list[dict[str, Any]] = []

    # C1 内容体量
    if len(content) < 200:
        checks.append({
            "name": "内容体量", "level": "warning",
            "detail": f"全文仅 {len(content)} 字，入库后检索价值有限，建议检查解析是否完整。",
        })

    # C2 页码标记（溯源能力）
    if len(content) >= 200 and "--- 第" not in content:
        checks.append({
            "name": "页码标记缺失", "level": "warning",
            "detail": "全文没有「--- 第N页 ---」分页标记，问答引用将无法定位到页码。",
        })

    # C3 向量化状态
    if chunk_count is None and mc is not None and doc_id:
        try:
            rows = mc.query(
                MILVUS_KNOWLEDGE_COLLECTION,
                filter=f'document_id == "{doc_id}"',
                output_fields=["chunk_id"],
                limit=2000,
            )
            chunk_count = len(rows)
        except Exception as exc:
            logger.warning("质检查 Milvus 失败 (%s): %s", doc_id, exc)
    if chunk_count == 0:
        checks.append({
            "name": "未向量化", "level": "critical",
            "detail": "文档没有对应向量块，检索永远不会命中。请重新上传或触发向量化。",
        })
    elif chunk_count is not None and chunk_count < 2 and len(content) > 3000:
        checks.append({
            "name": "切分过粗", "level": "info",
            "detail": f"长文（{len(content)} 字）只切了 {chunk_count} 个块，长文检索建议更细粒度切分。",
        })

    # C4 疑似重复（同名不同 ID）
    try:
        dup = await mongo.knowledge_documents.count_documents(
            {"guide_name": guide, "document_id": {"$ne": doc_id}}
        )
        if dup > 0:
            checks.append({
                "name": "疑似重复", "level": "warning",
                "detail": f"另有 {dup} 篇同名文档《{guide}》，可能造成引用混淆，建议核实后下架其一。",
            })
    except Exception as exc:
        logger.warning("质检重复检查失败 (%s): %s", doc_id, exc)

    # C5 分类建议
    suggested = _suggest_category(f"{guide} {content[:400]}")
    if suggested and suggested != doc.get("category"):
        checks.append({
            "name": "分类建议", "level": "info",
            "detail": f"内容特征更像「{suggested}」，当前分类「{doc.get('category') or '未分类'}」。",
        })

    return {
        "document_id": doc_id,
        "guide_name": guide,
        "category": doc.get("category", ""),
        "chunk_count": chunk_count,
        "content_len": len(content),
        "level": _worst_level(checks) if checks else "clean",
        "checks": checks,
    }


async def _persist_report(mongo: Any, report: dict[str, Any]) -> None:
    coll = _coll(mongo, "kb_quality_reports")
    await coll.update_one(
        {"document_id": report["document_id"]},
        {"$set": {**report, "updated_at": utcnow()}},
        upsert=True,
    )


async def inspect_and_record(mongo: Any, doc: dict[str, Any], *, mc: Any | None = None) -> dict[str, Any]:
    """单文档质检 + 落库（上传后自动触发用）。"""
    report = await inspect_document(mongo, doc, mc=mc)
    await _persist_report(mongo, report)
    return report


async def run_full_audit(mongo: Any, *, mc: Any | None = None) -> dict[str, Any]:
    """全库体检：轻量聚合（不拉全文），逐文档检查，批量落库，写审计汇总。"""
    now = utcnow()

    # 1) Milvus：一次扫描聚合每文档 chunk 数
    chunks_per_doc: dict[str, int] = {}
    if mc is not None:
        try:
            rows = mc.query(
                MILVUS_KNOWLEDGE_COLLECTION,
                filter="",
                output_fields=["document_id"],
                limit=16384,
            )
            for r in rows:
                did = r.get("document_id", "")
                if did:
                    chunks_per_doc[did] = chunks_per_doc.get(did, 0) + 1
        except Exception as exc:
            logger.warning("全库体检 Milvus 扫描失败: %s", exc)

    # 2) 同名重复组
    dup_groups: set[str] = set()
    dup_cursor = await mongo.knowledge_documents.aggregate(
        [{"$group": {"_id": "$guide_name", "n": {"$sum": 1}}},
         {"$match": {"n": {"$gt": 1}}}, {"$limit": 100}]
    )
    async for row in dup_cursor:
        dup_groups.add(row["_id"])

    # 3) 轻量文档字段（不拉全文）
    pipeline = [
        {"$project": {
            "document_id": 1, "guide_name": 1, "category": 1, "enabled": 1,
            "content_len": {"$strLenCP": {"$ifNull": ["$content", ""]}},
            "head": {"$substrCP": [{"$ifNull": ["$content", ""]}, 0, 400]},
        }},
    ]
    total = 0
    level_count = {"clean": 0, "info": 0, "warning": 0, "critical": 0}
    worst_samples: list[dict[str, Any]] = []

    docs_cursor = await mongo.knowledge_documents.aggregate(pipeline, allowDiskUse=True)
    async for doc in docs_cursor:
        if not doc.get("enabled"):
            continue
        total += 1
        checks: list[dict[str, Any]] = []
        # C1 体量
        clen = doc.get("content_len", 0)
        if clen < 200:
            checks.append({"name": "内容体量", "level": "warning",
                           "detail": f"全文仅 {clen} 字，建议检查解析是否完整。"})
        # C2 页码标记
        if clen >= 200 and "--- 第" not in doc.get("head", ""):
            checks.append({"name": "页码标记缺失", "level": "warning",
                           "detail": "开头 400 字未见分页标记，页码溯源可能不可用。"})
        # C3 向量化
        n_chunks = chunks_per_doc.get(doc.get("document_id", ""), 0)
        if n_chunks == 0:
            checks.append({"name": "未向量化", "level": "critical",
                           "detail": "没有对应向量块，检索不会命中。"})
        # C4 重复
        if doc.get("guide_name") in dup_groups:
            checks.append({"name": "疑似重复", "level": "warning",
                           "detail": "存在多篇同名文档，建议核实后下架其一。"})
        # C5 分类建议
        suggested = _suggest_category(f"{doc.get('guide_name', '')} {doc.get('head', '')}")
        if suggested and suggested != doc.get("category"):
            checks.append({"name": "分类建议", "level": "info",
                           "detail": f"内容特征更像「{suggested}」，当前分类「{doc.get('category') or '未分类'}」。"})

        level = _worst_level(checks) if checks else "clean"
        level_count[level] += 1
        report = {
            "document_id": doc.get("document_id", ""),
            "guide_name": doc.get("guide_name", ""),
            "category": doc.get("category", ""),
            "chunk_count": n_chunks,
            "content_len": clen,
            "level": level,
            "checks": checks,
        }
        await _persist_report(mongo, report)
        if checks and len(worst_samples) < 8:
            worst_samples.append({k: report[k] for k in ("document_id", "guide_name", "level", "checks")})

    # 4) 审计留痕
    summary = {
        "checked_at": str(now),
        "total": total,
        **level_count,
        "worst_samples": worst_samples,
    }
    await _coll(mongo, "audit_logs").insert_one({
        "id": f"{now.strftime('%Y%m%d%H%M%S')}-kb-audit",
        "actor_id": "system",
        "level": "critical" if level_count["critical"] else ("warning" if level_count["warning"] else "info"),
        "category": "kb_quality",
        "message": f"[知识库质检] 全库体检完成：{total} 篇，严重 {level_count['critical']}，警告 {level_count['warning']}",
        "detail": json_dumps(summary),
        "created_at": now,
    })
    return summary


def json_dumps(data: Any) -> str:
    import json as _json
    return _json.dumps(data, ensure_ascii=False, default=str)[:2000]
