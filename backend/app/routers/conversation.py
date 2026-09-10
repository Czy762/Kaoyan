"""Owner-scoped conversation persistence and stable SSE turn streaming."""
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

from ..core.config import settings
from ..multimodal.models import ChatMessage, ContentPart
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, require_owned_profile, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _find_matched_page(content: str, keywords: list[str]) -> int:
    """从含 '--- 第N页 ---' 标记的 content 中，找到第一个包含任一关键词的页面编号（1 起）。找不到返回 1。"""
    if not content:
        return 1
    # 按页面标记切分，保留分隔符
    parts = re.split(r'(--- 第(\d+)页 ---)', content)
    # parts: [text_before, marker, num, text_after, marker, num, ...]
    current_page = 1
    # 先看第一段（首页）
    first_chunk = parts[0]
    for kw in keywords:
        if kw and kw in first_chunk:
            return 1
    i = 1
    while i < len(parts) - 1:
        marker = parts[i]       # '--- 第N页 ---'
        page_num = int(parts[i + 1])  # N
        page_body = parts[i + 2] if i + 2 < len(parts) else ""
        for kw in keywords:
            if kw and kw in page_body:
                return page_num
        i += 3
    # 没匹配到但有页面标记，返回第一个有内容的页面
    if len(parts) > 1:
        try:
            return int(parts[2]) if len(parts) > 2 else current_page
        except (ValueError, IndexError):
            pass
    return current_page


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
        history = existing.get("messages", [])[-12:]

    async def events() -> AsyncIterator[str]:
        started = time.perf_counter()
        answer_parts: list[str] = []
        recipe_ids: list[str] = []
        citations: list[dict[str, Any]] = []
        metrics: dict[str, Any] = {"turn_id": turn_id, "agents": [], "started_at": now}
        yield _sse("accepted", {"conversation_id": conversation_id, "turn_id": turn_id})
        try:
            if not body.profile_ids and any(word in body.message for word in ("推荐", "菜单", "食谱", "计划", "怎么吃")):
                yield _sse("clarification", {
                    "conversation_id": conversation_id, "turn_id": turn_id,
                    "question": "请先选择至少一个健康档案，以便执行过敏原和饮食限制校验。",
                })
            # The orchestrator is injected when all specialist adapters are available; the
            # unified model remains a safe text fallback during staged deployments.
            official_recipes: list[dict[str, Any]] = []
            allowed_recipe_ids: set[str] = set()
            if profile_documents:
                from ..safety.validator import SafetyEngine
                from .plans import profile_constraint, recipe_candidate
                candidates_raw = [item async for item in mongo.recipes.find({
                    "$or": [{"is_enabled": True}, {"enabled": True}], "safety_complete": True,
                }).limit(40)]
                candidates = [recipe_candidate(item) for item in candidates_raw]
                constraints = SafetyEngine().union_constraints([profile_constraint(item) for item in profile_documents])
                validated = SafetyEngine().pre_validate(candidates, constraints)
                allowed_recipe_ids = set(validated.allowed_recipe_ids)
                official_recipes = [{
                    "recipe_id": str(item.get("recipe_id")), "name": item.get("name"),
                    "ingredients": item.get("ingredients", []), "nutrition": item.get("nutrition", {}),
                } for item in candidates_raw if item.get("recipe_id") in allowed_recipe_ids]
            
            # === RAG 检索（所有对话都执行，未选档案时仅走知识库） ===
            rag_hits: list[dict[str, Any]] = []
            try:
                from ..services.knowledge_service import get_knowledge_service
                _ks = get_knowledge_service()
                rag_hits = await _ks.search(query=body.message, top_k=3) or []
            except Exception as _rag_err:
                logger.warning(f"RAG 向量检索失败（降级为关键词匹配）: {_rag_err}")

            # === 关键词兜底检索：借鉴 Dify/FastGPT 混合检索思路 ===
            if not rag_hits:
                try:
                    import jieba
                    from ..core.mongo_db import get_collection
                    _col = await get_collection("knowledge_documents")

                    # ---- Query Rewriting：同义词扩展表（最小化领域适配） ----
                    _SYNONYM_MAP: dict[str, list[str]] = {
                        "流鼻涕": ["流涕", "鼻流", "鼻腔", "鼻溢"],
                        "鼻塞": ["通气", "鼻腔", "鼻堵"],
                        "打喷嚏": ["喷嚏"],
                        "咳嗽": ["干咳", "湿咳", "咳痰"],
                        "发烧": ["发热", "高烧", "体温"],
                        "头痛": ["头疼"],
                        "忽冷忽热": ["畏寒", "寒战", "发冷", "发热"],
                        "头晕": ["头昏"],
                        "咽痛": ["咽喉痛", "喉咙痛"],
                        "喉咙": ["咽喉"],
                        "肌肉酸痛": ["肌肉关节酸痛", "肌痛", "关节痛"],
                        "乏力": ["疲劳", "疲倦", "没力气"],
                        "食欲": ["饮食", "胃口"],
                        "呼吸道": ["上呼吸道", "呼吸"],
                        "流感": ["流行性感冒", "甲流", "乙流"],
                        "感冒": ["流感", "伤风"],
                        "呼吸困难": ["气促", "喘", "胸闷"],
                    }

                    _q = (body.message or "").strip()
                    # 1) jieba 分词（成熟方案替换 2-4 字滑窗）
                    _raw_words = [w.strip() for w in jieba.lcut(_q) if w.strip()]
                    _raw_words = [w for w in _raw_words if len(w) >= 2 and w not in ("怎么办", "什么", "怎么", "如何", "能", "可以", "吗", "啊", "呢")]
                    # 2) 同义词扩展：原始词 + 扩展词
                    _all_keywords: list[str] = []
                    for w in _raw_words:
                        _all_keywords.append(w)
                        _all_keywords.extend(_SYNONYM_MAP.get(w, []))
                    # 3) 对未命中同义词的词，也尝试做简单的单字覆盖（如"鼻"能匹配"鼻涕"）
                    _single_chars = [ch for ch in _q if ch in "咳嗽发烧头鼻涕打嚏咽喉痛乏肌酸寒暖呼痰"]
                    for ch in _single_chars:
                        _all_keywords.append(ch)
                    _all_keywords = list(dict.fromkeys(_all_keywords))[:25]

                    logger.info(f"Query Rewriting: raw={_raw_words} -> expanded={_all_keywords}")

                    _kw_filters = []
                    for kw in _all_keywords:
                        _kw_filters.append({"content": {"$regex": re.escape(kw), "$options": "i"}})
                        _kw_filters.append({"guide_name": {"$regex": re.escape(kw), "$options": "i"}})

                    if _kw_filters:
                        # 先拉所有匹配文档，再在内存里打分排序（类 BM25 思想）
                        _matched_docs = []
                        async for _d in _col.find(
                            {"enabled": True, "$or": _kw_filters},
                            {"document_id": 1, "guide_name": 1, "source_file": 1, "content": 1},
                        ).limit(10):
                            _c = _d.get("content", "") or ""
                            _g = _d.get("guide_name", "") or ""
                            _doc_text = _g + "\n" + _c
                            # 打分：匹配关键词数量 × 是否命中 guide_name（权重翻倍）
                            _hits = [kw for kw in _all_keywords if kw and kw in _doc_text]
                            _guide_hits = [kw for kw in _all_keywords if kw and kw in _g]
                            _score = len(_hits) + len(_guide_hits) * 2  # 标题命中权重更高
                            if _score <= 0:
                                continue
                            _matched_docs.append((_d, _c, _hits, _score))

                        # 按分数降序取 top 3
                        _matched_docs.sort(key=lambda x: x[3], reverse=True)
                        for _d, _c, _hits, _score in _matched_docs[:3]:
                            _real_page = _find_matched_page(_c, _hits)
                            rag_hits.append({
                                "document_id": _d.get("document_id"),
                                "guide_name": _d.get("guide_name"),
                                "source_file": _d.get("source_file"),
                                "content": _c[:1800],
                                "page": _real_page,
                                "score": _score,
                                "matched_keywords": _hits[:6],
                            })
                        if rag_hits:
                            logger.info(f"关键词兜底命中 {len(rag_hits)} 条 (score={rag_hits[0].get('score')}): {[h.get('guide_name') for h in rag_hits]}")
                except Exception as _kw_err:
                    logger.warning(f"关键词兜底检索也失败: {_kw_err}")
            # 收集 citations（前端点击跳转到 PDF 对应页）
            # Milvus 命中结果不含 source_file，按 document_id 从 MongoDB 补齐
            citations: list[dict[str, Any]] = []
            try:
                from ..core.mongo_db import get_collection
                _hit_ids = list({h.get("document_id") for h in rag_hits if h.get("document_id")})
                _docs = {
                    d.get("document_id"): d
                    async for d in (await get_collection("knowledge_documents")).find(
                        {"document_id": {"$in": _hit_ids}},
                        {"document_id": 1, "guide_name": 1, "source_file": 1},
                    )
                } if _hit_ids else {}
                for h in rag_hits:
                    if not h.get("document_id"):
                        continue
                    _doc = _docs.get(h.get("document_id"), {})
                    _source_file = _doc.get("source_file", "")
                    _page = int(h.get("page", 0) or 0)
                    citations.append({
                        "document_id": h.get("document_id", ""),
                        "guide_name": _doc.get("guide_name", "") or h.get("guide_name", ""),
                        "source_file": _source_file,
                        "page": _page,
                        "category": h.get("category", ""),
                        "preview_url": f"/api/knowledge/documents/{h.get('document_id', '')}/file-preview",
                        # 浏览器内置 PDF 查看器支持 #page=N 直接定位页码
                        "file_url": f"/uploads/knowledge/{_source_file}#page={max(_page, 1)}" if _source_file else "",
                    })
            except Exception as _cite_err:
                logger.warning(f"citations 组装失败（不影响回答）: {_cite_err}")

            # === 组装 system prompt：区分「未选档案 / 已选档案」 ===
            if not profile_documents:
                # 未选档案：仅基于知识库回答，禁止菜谱推荐，必须溯源
                system_parts = [
                    "你是膳食/健康知识助手。必须严格基于下方【知识库参考】中的内容回答，禁止编造知识库中不存在的任何信息。",
                    "回答策略：",
                    "- 若知识库内容与用户问题相关：基于知识库内容直接回答，末尾标注【来源】。",
                    "- 若知识库内容部分相关但不完全覆盖：先诚实说明'当前知识库主要涵盖[领域]，关于您提到的[具体问题]暂无专门指导，但可以基于知识库中[相关部分]给出以下建议'，然后回答相关部分。",
                    "- 若知识库内容完全不相关：说明'当前知识库暂无该问题的相关指导'，不要硬凑答案或编造内容。",
                    "回答末尾必须以'【来源】'形式列出引用条目（写明《指南名》第 X 页）。仅当实际引用了知识库内容时才输出【来源】。",
                    "未选中用户档案时禁止推荐具体菜谱或菜谱 ID。",
                    "仅讨论饮食与营养相关话题；不得诊断、开处方或建议调整用药。",
                ]
                if rag_hits:
                    kb_ctx = "\n\n【知识库参考（必须据此回答）】\n"
                    for r in rag_hits:
                        guide = r.get("guide_name", "") or r.get("source_file", "")
                        snippet = (r.get("content", "") or "")[:1500]
                        matched = r.get("matched_keywords", [])
                        match_hint = f"（匹配关键词：{'、'.join(matched)}）" if matched else ""
                        kb_ctx += f"- 《{guide}》第{r.get('page', 1)}页{match_hint}：{snippet}\n"
                    system_parts.append(kb_ctx)
            else:
                # 已选档案：知识库 + 用户档案 + 菜谱库（含做法）
                system_parts = [
                    "你是膳食规划助手。结合【用户档案】【知识库参考】【允许菜谱】进行个性化推荐。",
                    "回答策略：",
                    "- 若知识库内容与用户问题相关：结合档案+知识库+菜谱推荐回答，末尾标注【来源】。",
                    "- 若知识库内容部分相关：先诚实说明覆盖范围，再回答相关部分。",
                    "- 若知识库内容完全不相关：说明'当前知识库暂无该问题的相关指导'，但仍可基于菜谱库给出饮食建议。",
                    "涉及菜谱时只能引用下方允许菜谱 ID，不得编造菜名或 ID；信息不足时先澄清。",
                    "推荐菜谱时需说明菜品名称、食材、具体做法步骤。",
                    "回答末尾必须以'【来源】'形式列出引用条目（写明《指南名》第 X 页）。仅当实际引用了知识库内容时才输出【来源】。",
                    "仅讨论饮食与营养；不得诊断、开处方或建议调整用药；可分析用户发送的图片。",
                ]
                if rag_hits:
                    kb_ctx = "\n\n【知识库参考（必须据此回答，禁止编造膳食知识）】\n"
                    for r in rag_hits:
                        guide = r.get("guide_name", "") or r.get("source_file", "")
                        snippet = (r.get("content", "") or "")[:1500]
                        matched = r.get("matched_keywords", [])
                        match_hint = f"（匹配关键词：{'、'.join(matched)}）" if matched else ""
                        kb_ctx += f"- 《{guide}》第{r.get('page', 1)}页{match_hint}：{snippet}\n"
                    system_parts.append(kb_ctx)
                # 用户档案摘要
                profile_summaries = [
                    f"档案《{p.get('name', '未命名')}》：年龄{p.get('age', '未知')} 性别{p.get('sex', '未知')} "
                    f"身高{p.get('height', '未知')}cm 体重{p.get('weight', '未知')}kg "
                    f"慢病{p.get('chronic_conditions', []) or '无'} "
                    f"过敏原{p.get('allergens', []) or '无'} "
                    f"忌口{p.get('forbidden_ingredients', []) or '无'}"
                    for p in profile_documents
                ]
                system_parts.append("\n【当前用户档案】\n" + "\n".join(profile_summaries))
                # 允许菜谱（含做法步骤）— 复用 candidates_raw，避免重复查询
                full_recipes: list[dict[str, Any]] = []
                for item in candidates_raw:
                    rid = str(item.get("recipe_id") or item.get("id", ""))
                    if rid in allowed_recipe_ids:
                        full_recipes.append({
                            "recipe_id": rid,
                            "name": item.get("name", ""),
                            "ingredients": item.get("ingredients", []),
                            "steps": item.get("steps", []),
                        })
                if full_recipes:
                    recipe_ctx = "\n\n【允许菜谱（仅可引用下列 ID，需说明做法）】\n"
                    for r in full_recipes[:8]:
                        ings = "、".join(r.get("ingredients", []) or [])
                        sts = "；".join(r.get("steps", []) or [])
                        recipe_ctx += f"- ID: {r['recipe_id']} | {r['name']} | 食材：{ings} | 做法：{sts}\n"
                    system_parts.append(recipe_ctx)

            messages = [ChatMessage(role="system", content=" ".join(system_parts))]
            
            # 处理历史消息
            for item in history:
                role = item.get("role")
                if role in {"user", "assistant"}:
                    content = item.get("content", "")
                    hist_attachment_ids = item.get("attachment_ids", [])

                    if role == "user":
                        # 如果是用户消息且有附件，构建包含图片的消息
                        if hist_attachment_ids:
                            attachments_info = await mongo.uploads.find({
                                "id": {"$in": hist_attachment_ids}
                            }).to_list(length=len(hist_attachment_ids))
                            
                            if attachments_info:
                                parts = []
                                if content:
                                    parts.append(ContentPart(type="text", text=content))
                                for att in attachments_info:
                                    result = att.get("result", {})
                                    if result and isinstance(result, dict):
                                        # 使用 AI 识别的结果
                                        if att.get("kind") == "food" and "search_terms" in result:
                                            parts.append(ContentPart(
                                                type="text", 
                                                text=f"[用户上传了食物图片，AI 识别结果：{', '.join(result.get('search_terms', []))}]"
                                            ))
                                        elif att.get("kind") == "medical_report" and "metrics" in result:
                                            parts.append(ContentPart(
                                                type="text",
                                                text=f"[用户上传了体检报告，AI 识别结果：{len(result.get('metrics', []))} 个指标]"
                                            ))
                                if parts:
                                    messages.append(ChatMessage(role="user", content=parts))
                                    continue
                        # 普通文本消息
                        if content:
                            messages.append(ChatMessage(role="user", content=str(content)))
                    else:
                        # 助手消息
                        if content:
                            messages.append(ChatMessage(role="assistant", content=str(content)))
            
            # 处理当前消息（附件来自请求体，闭包读取入口处提取的 attachment_ids）
            current_attachments = []
            if attachment_ids:
                current_attachments = await mongo.uploads.find({
                    "id": {"$in": list(attachment_ids)}
                }).to_list(length=len(attachment_ids))
            
            # 构建当前用户消息
            if current_attachments:
                parts = []
                if body.message:
                    parts.append(ContentPart(type="text", text=body.message))
                
                # 添加附件识别结果
                for att in current_attachments:
                    result = att.get("result", {})
                    if result and isinstance(result, dict):
                        if att.get("kind") == "food" and "search_terms" in result:
                            parts.append(ContentPart(
                                type="text",
                                text=f"[食物识别结果：{', '.join(result.get('search_terms', []))}]"
                            ))
                        elif att.get("kind") == "medical_report" and "metrics" in result:
                            parts.append(ContentPart(
                                type="text",
                                text=f"[体检报告识别结果：{len(result.get('metrics', []))} 个指标]"
                            ))
                
                messages.append(ChatMessage(role="user", content=parts))
            else:
                # 普通文本消息
                messages.append(ChatMessage(role="user", content=body.message))
            
            generated_tokens: list[str] = []
            async for token in services.model_client.stream_text(messages):
                generated_tokens.append(token)
                answer_parts.append(token)
                yield _sse("token", {"conversation_id": conversation_id, "turn_id": turn_id, "token": token})
            answer = "".join(generated_tokens)
            # 流式完成后做菜谱 allowlist 检查（安全兜底，不阻断已发出的 token）
            mentioned_ids = set(re.findall(r"\b(?:recipe|r)[-_][A-Za-z0-9_-]+\b", answer, re.I))
            illegal_ids = mentioned_ids - allowed_recipe_ids
            if illegal_ids:
                yield _sse("warning", {
                    "conversation_id": conversation_id, "turn_id": turn_id,
                    "code": "recipe_allowlist_violation", "message": f"模型输出包含非正式菜谱 ID：{', '.join(illegal_ids)}，已被拦截",
                })
            recipe_ids = list(dict.fromkeys(re.findall(r"\b(?:recipe|r)[-_][A-Za-z0-9_-]+\b", answer, re.I)))
            if recipe_ids:
                enabled = mongo.recipes.find({"recipe_id": {"$in": recipe_ids}, "is_enabled": True})
                allowed = {doc["recipe_id"] async for doc in enabled}
                recipe_ids = [recipe_id for recipe_id in recipe_ids if recipe_id in allowed]
                yield _sse("plan_patch", {"conversation_id": conversation_id, "turn_id": turn_id, "recipe_ids": recipe_ids})
            if any(marker in body.message for marker in ("记住", "以后", "偏好", "忌口")):
                memory_id = new_id("memory")
                await mongo.memory_items.insert_one({
                    "memory_id": memory_id, "owner_id": owner_id,
                    "profile_id": body.profile_ids[0] if body.profile_ids else "unassigned",
                    "conversation_id": conversation_id, "kind": "recent_change", "content": body.message,
                    "source_type": "conversation", "source_ref": turn_id, "confidence": 0.6,
                    "confirmation_status": "candidate", "requires_user_confirmation": True,
                    "observed_at": utcnow(), "created_at": utcnow(),
                })
                yield _sse("memory_candidate", {
                    "conversation_id": conversation_id, "turn_id": turn_id,
                    "candidate": {"id": memory_id, "content": body.message, "requires_confirmation": True},
                })
            elapsed_ms = round((time.perf_counter() - started) * 1000)
            metrics.update({"latency_ms": elapsed_ms, "status": "completed", "recipe_ids": recipe_ids})
            assistant_message = {
                "id": new_id("msg"), "turn_id": turn_id, "role": "assistant", "content": answer,
                "recipe_ids": recipe_ids, "citations": citations, "agent_metrics": metrics,
                "created_at": utcnow(),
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
                "recipe_ids": recipe_ids, "citations": citations, "agent_metrics": metrics,
            })
        except Exception as exc:
            metrics.update({"status": "error", "latency_ms": round((time.perf_counter() - started) * 1000)})
            await mongo.agent_runs.insert_one({
                "id": new_id("run"), "owner_id": owner_id, "conversation_id": conversation_id,
                "turn_id": turn_id, **metrics, "error_type": type(exc).__name__, "created_at": utcnow(),
            })
            yield _sse("error", {"conversation_id": conversation_id, "turn_id": turn_id, "code": "turn_failed", "message": str(exc)})

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache", "X-Accel-Buffering": "no",
    })


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """删除对话会话（软删除）"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    
    # 检查对话是否存在且属于当前用户
    existing = await mongo.conversations.find_one({
        "id": conversation_id, 
        "owner_id": owner_id
    })
    if not existing:
        raise HTTPException(status_code=404, detail="对话不存在")
    
    # 软删除：标记 deleted_at
    await mongo.conversations.update_one(
        {"id": conversation_id, "owner_id": owner_id},
        {"$set": {"deleted_at": utcnow()}}
    )
    return {"ok": True, "message": "对话已删除"}
