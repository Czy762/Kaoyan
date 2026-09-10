"""Owner-scoped conversation persistence and stable SSE turn streaming.

考研助手对话链路：
1) 多智能体编排器（意图路由 -> 记忆/检索/计划 -> 回答）为默认路径；
2) 编排器不可用时降级为「知识库检索 + 提示词 + 直连模型」。
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from ..core.config import settings
from ..multimodal.models import ChatMessage, ContentPart
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, require_owned_profile, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

# 记忆写入触发词（备考相关信息沉淀到学习记忆）
_MEMORY_TRIGGERS = ("记住", "以后", "目标", "报考", "薄弱", "错题", "进度", "计划")
# 历史消息保留轮数
_HISTORY_LIMIT = 12


class ConversationTurnRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    profile_ids: list[str] = Field(default_factory=list, max_length=20)
    attachments: list[str | dict[str, Any]] = Field(default_factory=list, max_length=10)

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value.strip()


def _sse(event_type: str, payload: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps({'type': event_type, **payload}, ensure_ascii=False, default=str)}\n\n"


@router.get("")
async def list_conversations(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    query = {"owner_id": current_user["user_id"], "deleted_at": {"$exists": False}}
    cursor = mongo.conversations.find(query).sort("updated_at", -1).skip((page - 1) * page_size).limit(page_size)
    items = [public_document(item) async for item in cursor]
    total = await mongo.conversations.count_documents(query)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    document = await mongo.conversations.find_one({
        "id": conversation_id, "owner_id": current_user["user_id"], "deleted_at": {"$exists": False}
    })
    if document is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    return public_document(document)


# --------------------------------------------------------------------------
# 辅助函数
# --------------------------------------------------------------------------

_TOPIC_WORDS = (
    "数学", "英语", "政治", "专业课", "极限", "导数", "积分", "矩阵", "概率",
    "词汇", "长难句", "阅读", "真题", "错题", "计划", "阶段", "马原", "史纲",
)


def _topic_keys(message: str) -> list[str]:
    return [word for word in _TOPIC_WORDS if word in message]


def _attachment_summary(att: dict[str, Any]) -> str:
    """把上传附件的结果转成文本摘要（供模型理解附件内容）。"""
    result = att.get("result") or {}
    if not isinstance(result, dict):
        return ""
    if result.get("search_terms"):
        return f"AI 识别内容：{'、'.join(result['search_terms'])}"
    if result.get("metrics"):
        return f"已提取 {len(result['metrics'])} 个结构化指标"
    return ""


async def _retrieve_knowledge(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """知识库检索（Milvus 向量 + MongoDB BM25 兜底）。"""
    try:
        from ..services.knowledge_service import get_knowledge_service
        hits = await get_knowledge_service().search(query=query, top_k=top_k)
        return hits or []
    except Exception as exc:
        logger.warning("知识库检索失败: %s", exc)
        return []


async def _build_citations(mongo: Any, rag_hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """由检索命中结果组装前端可点击的引用条目。"""
    citations: list[dict[str, Any]] = []
    try:
        from ..core.mongo_db import get_collection
        hit_ids = list({h.get("document_id") for h in rag_hits if h.get("document_id")})
        docs = {
            d.get("document_id"): d
            async for d in (await get_collection("knowledge_documents")).find(
                {"document_id": {"$in": hit_ids}},
                {"document_id": 1, "guide_name": 1, "source_file": 1, "category": 1, "sub_category": 1},
            )
        } if hit_ids else {}
        for h in rag_hits:
            doc_id = h.get("document_id")
            if not doc_id:
                continue
            doc = docs.get(doc_id, {})
            source_file = doc.get("source_file", "")
            page = int(h.get("page", 0) or 0)
            citations.append({
                "document_id": doc_id,
                "guide_name": doc.get("guide_name", "") or h.get("guide_name", ""),
                "source_file": source_file,
                "page": page,
                "category": h.get("category", "") or doc.get("category", ""),
                "sub_category": doc.get("sub_category", ""),
                "preview_url": f"/api/knowledge/documents/{doc_id}/file-preview",
                "file_url": f"/uploads/knowledge/{source_file}#page={max(page, 1)}" if source_file else "",
            })
    except Exception as exc:
        logger.warning("citations 组装失败（不影响回答）: %s", exc)
    return citations


def _fallback_system_prompt(rag_hits: list[dict[str, Any]]) -> list[str]:
    """直连模型兜底路径的系统提示词（考研助手）。"""
    system_parts = [
        "你是考研智能学习助手，负责知识点答疑、题目讲解与备考规划。"
        "必须严格基于下方【知识库参考】中的内容回答，禁止编造知识库中不存在的知识点、答案或数据。",
        "回答策略：",
        "- 若知识库内容与问题相关：基于知识库内容直接回答，末尾以【来源】列出引用（《资料名》第X页）。",
        "- 若知识库内容部分相关：先说明覆盖范围，再回答相关部分。",
        "- 若知识库内容完全不相关：说明'当前知识库暂无该问题的相关资料'，可给出一般性学习建议，不要硬凑答案。",
        "题目讲解顺序：先给解题思路，再给答案与易错点。",
    ]
    if rag_hits:
        kb_ctx = "\n\n【知识库参考（必须据此回答）】\n"
        for r in rag_hits:
            guide = r.get("guide_name", "") or r.get("source_file", "")
            snippet = (r.get("content", "") or "")[:1500]
            kb_ctx += f"- 《{guide}》第{r.get('page', 1)}页：{snippet}\n"
        system_parts.append(kb_ctx)
    return system_parts


async def _write_memory(services: Any, profile_id: str, content: str, turn_id: str) -> str | None:
    """把备考相关信息写入学习记忆（recent_change 候选）。"""
    try:
        if services.durable_memory is None:
            return None
        from ..memory.models import MemoryItem
        item = MemoryItem(
            memory_id=new_id("memory"),
            profile_id=profile_id,
            kind="recent_change",
            content=content,
            source_type="conversation",
            source_ref=turn_id,
            confidence=0.6,
            confirmation_status="candidate",
        )
        await services.durable_memory.save_candidate(item)
        return item.memory_id
    except Exception as exc:
        logger.warning("记忆写入失败: %s", exc)
        return None


# --------------------------------------------------------------------------
# 对话轮次（SSE 流式）
# --------------------------------------------------------------------------

@router.post("/{conversation_id}/turns")
async def create_conversation_turn(
    conversation_id: str,
    body: ConversationTurnRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
) -> StreamingResponse:
    services = services_from(request)
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    profile_documents: list[dict[str, Any]] = []
    attachment_ids = [
        item if isinstance(item, str) else str(item.get("id") or "") for item in body.attachments
    ]
    attachment_ids = [item for item in attachment_ids if item]
    for profile_id in body.profile_ids:
        profile_documents.append(await require_owned_profile(mongo, profile_id, owner_id))
    if attachment_ids:
        owned = await mongo.uploads.count_documents({"id": {"$in": attachment_ids}, "owner_id": owner_id})
        if owned != len(set(attachment_ids)):
            raise HTTPException(status_code=404, detail="attachment not found")
    if services.model_client is None and services.orchestrator is None:
        raise HTTPException(status_code=503, detail="model runtime unavailable")

    now = utcnow()
    turn_id = new_id("turn")
    user_message = {
        "id": new_id("msg"), "turn_id": turn_id, "role": "user", "content": body.message,
        "profile_ids": body.profile_ids, "attachments": body.attachments, "attachment_ids": attachment_ids, "created_at": now,
    }
    existing = await mongo.conversations.find_one({"id": conversation_id, "owner_id": owner_id})
    if existing is None:
        await mongo.conversations.insert_one({
            "id": conversation_id, "owner_id": owner_id, "title": body.message[:80],
            "profile_ids": body.profile_ids, "messages": [user_message], "created_at": now,
            "updated_at": now, "version": 1,
        })
        history: list[dict[str, Any]] = []
    else:
        await mongo.conversations.update_one(
            {"id": conversation_id, "owner_id": owner_id},
            {"$push": {"messages": user_message}, "$set": {"updated_at": now, "profile_ids": body.profile_ids}, "$inc": {"version": 1}},
        )
        history = existing.get("messages", [])[-_HISTORY_LIMIT:]

    async def events() -> AsyncIterator[str]:
        started = time.perf_counter()
        answer_parts: list[str] = []
        citations: list[dict[str, Any]] = []
        metrics: dict[str, Any] = {"turn_id": turn_id, "agents": [], "started_at": now}
        yield _sse("accepted", {"conversation_id": conversation_id, "turn_id": turn_id})
        try:
            # 备考档案（当前取第一个档案，聚焦备考相关字段）
            study_profile: dict[str, Any] = {}
            if profile_documents:
                p = profile_documents[0]
                study_profile = {
                    "name": p.get("name", ""),
                    "preferences": p.get("preferences", {}),
                }
            # 附件（题目图片等，图片直接交给多模态模型识别）
            attachment_infos: list[dict[str, Any]] = []
            if attachment_ids:
                attachment_infos = await mongo.uploads.find({"id": {"$in": attachment_ids}}).to_list(
                    length=len(attachment_ids)
                )
            context_attachments = [
                {
                    "id": att.get("id", ""),
                    "kind": att.get("kind", ""),
                    "image_url": att.get("image_data_url", ""),
                    "summary": _attachment_summary(att),
                }
                for att in attachment_infos
            ]

            profile_id = body.profile_ids[0] if body.profile_ids else "default"
            profile_version = 0
            history_summary = [
                {"role": item.get("role"), "content": (item.get("content", "") or "")[:500]}
                for item in history[-6:]
                if item.get("role") in {"user", "assistant"} and item.get("content")
            ]

            if services.orchestrator is not None:
                # === 默认路径：多智能体编排器 ===
                from ..agents.models import AgentContext

                context = AgentContext(
                    turn_id=turn_id,
                    conversation_id=conversation_id,
                    owner_id=owner_id,
                    profile_id=profile_id,
                    profile_version=profile_version,
                    user_message=body.message,
                    topic_keys=_topic_keys(body.message),
                    study_profile=study_profile,
                    attachments=context_attachments,
                    metadata={"history": history_summary},
                )
                async for token in services.orchestrator.stream(context):
                    answer_parts.append(token)
                    yield _sse("token", {"conversation_id": conversation_id, "turn_id": turn_id, "token": token})

                evidence = getattr(services.orchestrator, "last_evidence", [])
                warnings = getattr(services.orchestrator, "last_warnings", [])
                intent = getattr(services.orchestrator, "last_intent", None)
                for warning in warnings:
                    yield _sse("warning", {
                        "conversation_id": conversation_id, "turn_id": turn_id,
                        "code": "agent_warning", "message": warning,
                    })
                if intent is not None:
                    metrics["agents"] = [intent.value]
                citations = await _citations_from_evidence(mongo, evidence)
            else:
                # === 兜底路径：知识库检索 + 直连模型 ===
                rag_hits = await _retrieve_knowledge(body.message, top_k=3)
                citations = await _build_citations(mongo, rag_hits)
                system_parts = _fallback_system_prompt(rag_hits)
                messages = [ChatMessage(role="system", content=" ".join(system_parts))]

                for item in history:
                    role = item.get("role")
                    if role not in {"user", "assistant"}:
                        continue
                    content = item.get("content", "")
                    if not content:
                        continue
                    messages.append(ChatMessage(role=role, content=str(content)[:2000]))

                current_parts: list[ContentPart] = []
                if body.message:
                    current_parts.append(ContentPart(type="text", text=body.message))
                for att in context_attachments:
                    if att.get("image_url"):
                        current_parts.append(ContentPart(type="image_url", url=att["image_url"]))
                    if att.get("summary"):
                        current_parts.append(ContentPart(
                            type="text", text=f"[附件识别结果：{att['summary']}]"
                        ))
                messages.append(
                    ChatMessage(role="user", content=current_parts if current_parts else body.message)
                )

                async for token in services.model_client.stream_text(messages):
                    answer_parts.append(token)
                    yield _sse("token", {"conversation_id": conversation_id, "turn_id": turn_id, "token": token})

            answer = "".join(answer_parts)

            # 备考信息沉淀到学习记忆（候选，需用户确认后才进入长期记忆）
            memory_id = None
            if any(marker in body.message for marker in _MEMORY_TRIGGERS):
                memory_id = await _write_memory(services, profile_id, body.message, turn_id)
            if memory_id:
                yield _sse("memory_candidate", {
                    "conversation_id": conversation_id, "turn_id": turn_id,
                    "candidate": {"id": memory_id, "content": body.message, "requires_confirmation": True},
                })

            elapsed_ms = round((time.perf_counter() - started) * 1000)
            metrics.update({"latency_ms": elapsed_ms, "status": "completed"})
            assistant_message = {
                "id": new_id("msg"), "turn_id": turn_id, "role": "assistant", "content": answer,
                "citations": citations, "agent_metrics": metrics, "created_at": utcnow(),
            }
            await mongo.conversations.update_one(
                {"id": conversation_id, "owner_id": owner_id},
                {"$push": {"messages": assistant_message}, "$set": {"updated_at": utcnow()}, "$inc": {"version": 1}},
            )
            await mongo.agent_runs.insert_one({
                "id": new_id("run"), "owner_id": owner_id, "conversation_id": conversation_id,
                "turn_id": turn_id, **metrics, "created_at": utcnow(),
            })
            await services.redis.set_json(
                f"{settings.REDIS_KEY_PREFIX}:conversation:{owner_id}:{conversation_id}",
                {"turn_id": turn_id, "profile_ids": body.profile_ids, "last_message": answer[-1000:]},
                settings.WORKING_MEMORY_TTL_SECONDS,
            )
            yield _sse("completed", {
                "conversation_id": conversation_id, "turn_id": turn_id, "message": public_document(assistant_message),
                "citations": citations, "agent_metrics": metrics,
            })
        except Exception as exc:
            logger.exception("对话轮次失败")
            metrics.update({"status": "error", "latency_ms": round((time.perf_counter() - started) * 1000)})
            await mongo.agent_runs.insert_one({
                "id": new_id("run"), "owner_id": owner_id, "conversation_id": conversation_id,
                "turn_id": turn_id, **metrics, "error_type": type(exc).__name__, "created_at": utcnow(),
            })
            yield _sse("error", {"conversation_id": conversation_id, "turn_id": turn_id, "code": "turn_failed", "message": str(exc)})

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache", "X-Accel-Buffering": "no",
    })


async def _citations_from_evidence(mongo: Any, evidence: list[Any]) -> list[dict[str, Any]]:
    """由编排器的检索证据组装前端引用条目（补齐 source_file）。"""
    citations: list[dict[str, Any]] = []
    try:
        from ..core.mongo_db import get_collection
        doc_ids = list({item.source_ref for item in evidence if item.source_ref})
        docs = {
            d.get("document_id"): d
            async for d in (await get_collection("knowledge_documents")).find(
                {"document_id": {"$in": doc_ids}},
                {"document_id": 1, "guide_name": 1, "source_file": 1, "category": 1, "sub_category": 1},
            )
        } if doc_ids else {}
        for item in evidence:
            doc_id = item.source_ref
            if not doc_id:
                continue
            doc = docs.get(doc_id, {})
            source_file = doc.get("source_file", "")
            page = max(int(item.page or 0), 1)
            citations.append({
                "document_id": doc_id,
                "guide_name": doc.get("guide_name", "") or item.title,
                "source_file": source_file,
                "page": page,
                "category": item.category or doc.get("category", ""),
                "sub_category": doc.get("sub_category", ""),
                "preview_url": f"/api/knowledge/documents/{doc_id}/file-preview",
                "file_url": f"/uploads/knowledge/{source_file}#page={page}" if source_file else "",
            })
    except Exception as exc:
        logger.warning("citations 组装失败（不影响回答）: %s", exc)
    return citations


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """删除对话会话（软删除）"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]

    existing = await mongo.conversations.find_one({
        "id": conversation_id,
        "owner_id": owner_id
    })
    if not existing:
        raise HTTPException(status_code=404, detail="对话不存在")

    await mongo.conversations.update_one(
        {"id": conversation_id, "owner_id": owner_id},
        {"$set": {"deleted_at": utcnow()}}
    )
    return {"ok": True, "message": "对话已删除"}
