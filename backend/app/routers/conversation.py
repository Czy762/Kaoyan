"""Owner-scoped conversation persistence and stable SSE turn streaming.

考研助手对话链路：
1) 多智能体编排器（意图路由 -> 记忆/检索/计划 -> 回答）为默认路径；
2) 编排器不可用时降级为「知识库检索 + 提示词 + 直连模型」。
"""
from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from bson import ObjectId

from ..core.config import settings
from ..multimodal.models import ChatMessage, ContentPart
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, require_owned_profile, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

# 记忆写入触发词（备考相关信息沉淀到学习记忆）
_MEMORY_TRIGGERS = ("记住", "以后", "目标", "报考", "薄弱", "错题", "进度", "计划")
# 历史消息保留轮数


def _parse_used_sources(answer: str) -> set[str] | None:
    """解析 LLM 回答末尾的【来源】行，返回实际引用到的资料名集合。

    AI 会优化表述、不照抄原文，因此只按"资料名"粗粒度匹配；
    没有【来源】行时返回 None（调用方走兜底策略）。
    """
    if not answer:
        return None
    src_line = None
    for ln in reversed(answer.splitlines()):
        s = ln.strip()
        if not s:
            continue
        if "【来源】" in s or s.startswith("来源") or "来源：" in s or "来源:" in s:
            src_line = s
        break
    if not src_line:
        return None
    body = (
        src_line.replace("【来源】", "")
        .replace("来源：", "")
        .replace("来源:", "")
        .replace("（", "(")
        .replace("）", ")")
    )
    body = re.sub(r"\(第?\d+页?\)", "", body)
    parts = re.split(r"[、，,；;]", body)
    names = {p.strip() for p in parts if p.strip() and p.strip() not in ("无", "暂无", "-")}
    return names or None


def _strip_source_line(answer: str) -> str:
    """从回答正文移除末尾的【来源】行（引用区已单独展示，避免重复）。"""
    lines = answer.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if "【来源】" in lines[i] or lines[i].strip().startswith("来源"):
            lines.pop(i)
            break
    return "\n".join(lines).strip()


def _filter_citations_by_sources(citations: list[dict[str, Any]], used: set[str] | None) -> list[dict[str, Any]]:
    """只保留 LLM 实际引用到的文档；匹配失败时保留原样防止误杀。"""
    if not used:
        return citations
    kept = []
    for c in citations:
        g = c.get("guide_name") or ""
        if g and any(u and (u in g or g in u) for u in used):
            kept.append(c)
    return kept or citations
_HISTORY_LIMIT = 12


class ConversationTurnRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    profile_ids: list[str] = Field(default_factory=list, max_length=20)
    attachments: list[str | dict[str, Any]] = Field(default_factory=list, max_length=10)
    knowledge_document_id: str = Field(
        default="", description="知识库文档上下文：非空时本轮检索限定在该文档内（从知识库跳转提问）"
    )

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value.strip()


def _sse(event_type: str, payload: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps({'type': event_type, **payload}, ensure_ascii=False, default=str)}\n\n"


async def _strip_hidden_citations(mongo: Any, conv: dict[str, Any], visible_only: bool) -> dict[str, Any]:
    """历史会话回读时：普通用户剥离 user_visible=False 的文档引用（真题不回显）；
    对所有用户刷新旧引用（补齐 source_file/file_url 哈希名、规范 document_id），
    文档已不存在（或源文件缺失）的引用直接移除，避免前端出现"无文件地址"或 404。"""
    try:
        messages = conv.get("messages") or []
        refs: set[str] = set()
        for m in messages:
            for c in (m.get("citations") or []):
                if c.get("document_id"):
                    refs.add(str(c.get("document_id")))
        if not refs:
            return conv
        # 兼容历史 Milvus 存量：document_id 可能是 Mongo _id(24位hex) 或 doc-xxx
        ref_oids = []
        for _rid in list(refs):
            if len(_rid) == 24 and all(ch in "0123456789abcdefABCDEF" for ch in _rid):
                try:
                    ref_oids.append(ObjectId(_rid))
                except Exception:
                    pass
        conds = []
        if refs:
            conds.append({"document_id": {"$in": list(refs)}})
        if ref_oids:
            conds.append({"_id": {"$in": ref_oids}})
        query = {"$or": conds} if len(conds) > 1 else conds[0]
        docs = {}
        async for d in mongo.knowledge_documents.find(
            query,
            {"document_id": 1, "guide_name": 1, "source_file": 1, "user_visible": 1},
        ):
            docs[d.get("document_id")] = d
            docs[str(d.get("_id"))] = d
        for m in messages:
            kept = []
            for c in (m.get("citations") or []):
                doc_id = c.get("document_id")
                if not doc_id:
                    continue
                doc = docs.get(str(doc_id))
                if doc is None:
                    continue  # 文档已不存在：移除引用，避免"无文件地址"/404
                if visible_only and not doc.get("user_visible", True):
                    continue  # 普通用户：真题引用不下发
                canonical = doc.get("document_id", doc_id)
                source_file = doc.get("source_file", "")
                c["document_id"] = canonical
                c["guide_name"] = doc.get("guide_name", "") or c.get("guide_name", "")
                c["source_file"] = source_file
                c["preview_url"] = f"/api/knowledge/documents/{canonical}/file-preview"
                c["file_url"] = f"/uploads/knowledge/{source_file}#page={max(int(c.get('page') or 0), 1)}" if source_file else ""
                kept.append(c)
            m["citations"] = kept
        return conv
    except Exception:
        return conv


@router.get("")
async def list_conversations(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    query = {"owner_id": current_user["user_id"], "deleted_at": {"$exists": False}}
    visible_only = current_user.get("role") != "admin"
    cursor = mongo.conversations.find(query).sort("updated_at", -1).skip((page - 1) * page_size).limit(page_size)
    items = [await _strip_hidden_citations(mongo, public_document(item), visible_only) async for item in cursor]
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
    return await _strip_hidden_citations(mongo, public_document(document), current_user.get("role") != "admin")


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


async def _attachment_image_url(att: dict[str, Any]) -> str:
    """附件图片转模型可用的 data URL：旧数据用已存的 base64；新数据从 /uploads 静态文件读取。"""
    legacy = att.get("image_data_url")
    if legacy:
        return legacy
    relative = att.get("image_url") or ""
    if not relative.startswith("/uploads/"):
        return ""
    try:
        from pathlib import Path as _Path
        file_path = _Path(settings.UPLOAD_DIR) / relative[len("/uploads/"):]
        data = file_path.read_bytes()
        if not data:
            return ""
        import base64
        mime = att.get("mime_type") or "image/jpeg"
        return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
    except Exception:
        logger.warning("Read upload image failed: %s", relative)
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


async def _build_citations(mongo: Any, rag_hits: list[dict[str, Any]], visible_only: bool = False) -> list[dict[str, Any]]:
    """由检索命中结果组装前端可点击的引用条目。visible_only 时过滤 user_visible=False 的文档（真题不向普通用户下发）。

    兼容历史 Milvus 存量：命中里的 document_id 可能是 Mongo _id(24位hex)，按
    document_id 或 _id 双路匹配文档，命中后统一使用规范 document_id（doc-xxx）。
    """
    citations: list[dict[str, Any]] = []
    try:
        from ..core.mongo_db import get_collection
        seen_docs: set[str] = set()
        hit_ids = list({h.get("document_id") for h in rag_hits if h.get("document_id")})
        hit_oids = []
        for _hid in hit_ids:
            if len(_hid) == 24 and all(ch in "0123456789abcdefABCDEF" for ch in _hid):
                try:
                    hit_oids.append(ObjectId(_hid))
                except Exception:
                    pass
        conds = []
        if hit_ids:
            conds.append({"document_id": {"$in": hit_ids}})
        if hit_oids:
            conds.append({"_id": {"$in": hit_oids}})
        docs = {}
        if conds:
            query = {"$or": conds} if len(conds) > 1 else conds[0]
            async for d in (await get_collection("knowledge_documents")).find(
                query,
                {"document_id": 1, "guide_name": 1, "source_file": 1, "category": 1, "sub_category": 1, "user_visible": 1},
            ):
                docs[d.get("document_id")] = d
                docs[str(d.get("_id"))] = d
        for h in rag_hits:
            doc_id = h.get("document_id")
            if not doc_id:
                continue
            if doc_id in seen_docs:
                continue
            seen_docs.add(doc_id)
            doc = docs.get(doc_id)
            if doc is None:
                continue
            if visible_only and not doc.get("user_visible", True):
                continue
            source_file = doc.get("source_file", "")
            page = int(h.get("page", 0) or 0)
            canonical_doc_id = doc.get("document_id", doc_id)
            citations.append({
                "document_id": canonical_doc_id,
                "guide_name": doc.get("guide_name", "") or h.get("guide_name", ""),
                "source_file": source_file,
                "page": page,
                "snippet": (h.get("content") or "")[:200],
                "category": h.get("category", "") or doc.get("category", ""),
                "sub_category": doc.get("sub_category", ""),
                "preview_url": f"/api/knowledge/documents/{canonical_doc_id}/file-preview",
                "file_url": f"/uploads/knowledge/{source_file}#page={max(page, 1)}" if source_file else "",
            })
    except Exception as exc:
        logger.warning("citations 组装失败（不影响回答）: %s", exc)
    return citations


def _fallback_system_prompt(rag_hits: list[dict[str, Any]]) -> list[str]:
    """直连模型兜底路径的系统提示词（考研助手）。"""
    system_parts = [
        "你是考研智能学习助手，帮考研学生答疑、讲题、做备考规划，语气像学长学姐交流，自然亲切。"
        "回答优先依据下方【知识库参考】中的资料，引用处标注《资料名》第X页；没有依据的内容不编造。",
        "回答策略：",
        "- 知识库能覆盖：直接清晰作答；正文里不要出现《资料名》或页码之类的标注，"
        "参考资料统一在回答末尾用一行【来源】列出资料名（页码非 0 时附页码，去重即可）。",
        "- 部分覆盖：先答有依据的部分，再说明其余暂缺。",
        "- 完全不相关：自然地说明当前资料库还没覆盖这类问题，别生硬复述免责声明，也别用"
        "'我无法根据现有资料'这类官方腔；随后给出通用学习建议或反问一句引导方向，帮忙把问题落到能答的范围内。",
        "题目讲解顺序：先给解题思路，再给答案与易错点。",
    ]
    if rag_hits:
        kb_ctx = "\n\n【知识库参考片段】\n"
        for i, r in enumerate(rag_hits, 1):
            snippet = (r.get("content", "") or "")[:1500]
            kb_ctx += f"片段{i}：{snippet}\n"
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
    # 普通用户禁止指定真题（user_visible=False）作为文档级问答上下文
    if body.knowledge_document_id and current_user.get("role") != "admin":
        kdoc = await mongo.knowledge_documents.find_one(
            {"document_id": body.knowledge_document_id}, {"user_visible": 1}
        )
        if kdoc is None or not kdoc.get("user_visible", True):
            raise HTTPException(status_code=404, detail="文档不存在")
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
                    "image_url": await _attachment_image_url(att),
                    "summary": _attachment_summary(att),
                }
                for att in attachment_infos
            ]

            # 未显式选择档案时，使用该用户自己的默认档案（id=owner_id），保证记忆按用户隔离
            profile_id = body.profile_ids[0] if body.profile_ids else owner_id
            profile_version = 0
            history_summary = [
                {"role": item.get("role"), "content": (item.get("content", "") or "")[:800]}
                for item in history[-8:]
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
                    knowledge_document_id=body.knowledge_document_id,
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
                citations = await _citations_from_evidence(mongo, evidence, visible_only=current_user.get("role") != "admin")
                # 考点梳理：结构化考点清单 + 关联图谱数据随 SSE 推送，前端渲染卡片与图谱
                exam_point = getattr(services.orchestrator, "last_exam_point", None)
                if exam_point is not None:
                    payload_exam = exam_point.model_dump()
                    yield _sse("exam_point", {
                        "conversation_id": conversation_id, "turn_id": turn_id,
                        "exam_point": payload_exam,
                    })
            else:
                # === 兜底路径：知识库检索 + 直连模型 ===
                rag_hits = await _retrieve_knowledge(body.message, top_k=3)
                citations = await _build_citations(mongo, rag_hits, visible_only=current_user.get("role") != "admin")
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

            # 只展示 LLM 实际引用到的资料：解析【来源】行过滤 citations，并从正文移除该行
            used_sources = _parse_used_sources(answer)
            if used_sources:
                citations = _filter_citations_by_sources(citations, used_sources)
                answer = _strip_source_line(answer)

            # 前端只显示相关度最高的前 2 条参考资料（citations 已按检索得分排序，取头部即 top-2）
            citations = citations[:2]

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
            assistant_message: dict[str, Any] = {
                "id": new_id("msg"), "turn_id": turn_id, "role": "assistant", "content": answer,
                "citations": citations, "agent_metrics": metrics, "created_at": utcnow(),
            }
            exam_point = getattr(services.orchestrator, "last_exam_point", None) if services.orchestrator is not None else None
            if exam_point is not None:
                assistant_message["exam_point"] = exam_point.model_dump()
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


async def _citations_from_evidence(mongo: Any, evidence: list[Any], visible_only: bool = False) -> list[dict[str, Any]]:
    """由编排器的检索证据组装前端引用条目（补齐 source_file）。visible_only 时过滤 user_visible=False 的文档。

    兼容历史 Milvus 存量：source_ref 可能是 Mongo _id(24位hex)，按 document_id 或 _id 双路匹配。
    """
    citations: list[dict[str, Any]] = []
    try:
        from ..core.mongo_db import get_collection
        seen_docs: set[str] = set()
        doc_ids = list({item.source_ref for item in evidence if item.source_ref})
        ref_oids = []
        for _rid in doc_ids:
            if len(_rid) == 24 and all(ch in "0123456789abcdefABCDEF" for ch in _rid):
                try:
                    ref_oids.append(ObjectId(_rid))
                except Exception:
                    pass
        conds = []
        if doc_ids:
            conds.append({"document_id": {"$in": doc_ids}})
        if ref_oids:
            conds.append({"_id": {"$in": ref_oids}})
        docs = {}
        if conds:
            query = {"$or": conds} if len(conds) > 1 else conds[0]
            async for d in (await get_collection("knowledge_documents")).find(
                query,
                {"document_id": 1, "guide_name": 1, "source_file": 1, "category": 1, "sub_category": 1, "user_visible": 1},
            ):
                docs[d.get("document_id")] = d
                docs[str(d.get("_id"))] = d
        for item in evidence:
            doc_id = item.source_ref
            if not doc_id:
                continue
            if doc_id in seen_docs:
                continue
            seen_docs.add(doc_id)
            doc = docs.get(str(doc_id))
            if doc is None:
                continue
            if visible_only and not doc.get("user_visible", True):
                continue
            source_file = doc.get("source_file", "")
            # page=0 表示该文档没有页码信息（批量导入的考点文本）；不要伪造成第 1 页，
            # 前端据此决定是否显示 pN 徽标。PDF 锚点仍需要 >=1 的页码。
            page = int(item.page or 0)
            canonical_doc_id = doc.get("document_id", doc_id)
            citations.append({
                "document_id": canonical_doc_id,
                "guide_name": doc.get("guide_name", "") or item.title,
                "source_file": source_file,
                "page": page,
                "snippet": (item.snippet or "")[:200],
                "category": item.category or doc.get("category", ""),
                "sub_category": doc.get("sub_category", ""),
                "preview_url": f"/api/knowledge/documents/{canonical_doc_id}/file-preview",
                "file_url": f"/uploads/knowledge/{source_file}#page={max(page, 1)}" if source_file else "",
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

    # 幂等删除：会话不存在或已删除均视为成功，便于清理本地残留
    result = await mongo.conversations.update_one(
        {"id": conversation_id, "owner_id": owner_id},
        {"$set": {"deleted_at": utcnow()}}
    )
    return {"ok": True, "message": "对话已删除"}


@router.delete("/{conversation_id}/messages")
async def clear_conversation_messages(
    conversation_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """清空会话消息（会话本身保留）——与前端"清空当前会话"联动，避免刷新后消息回读。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    result = await mongo.conversations.update_one(
        {"id": conversation_id, "owner_id": owner_id, "deleted_at": {"$exists": False}},
        {"$set": {"messages": [], "updated_at": utcnow()}, "$inc": {"version": 1}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="conversation not found")
    return {"ok": True, "message": "会话消息已清空"}
