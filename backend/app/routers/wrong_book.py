"""错题本 / 个人题目本 API：题目增删改查 + 上传识别 + 判分复习 + AI 错因分析。

数据按 owner_id 严格隔离，每个用户只管理自己的题目（错题 / 手动上传 / 练习答错）。
"""
from __future__ import annotations

import base64
import json
import logging
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, Request, UploadFile

from ..core.config import settings
from ..multimodal.models import ChatMessage, ContentPart
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/wrong-book", tags=["错题本"])

STATUSES = ("未掌握", "复习中", "已掌握")
REASONS = ("知识点薄弱", "粗心大意", "审题偏差", "方法不会", "时间不足", "计算错误", "其他")
SOURCES = ("practice", "upload", "manual")

# 艾宾浩斯复习间隔（天）：按已复习次数递进
_REVIEW_INTERVALS_DAYS = (1, 3, 7, 14, 30)
# 答对次数达到后自动「已掌握」
_MASTER_REVIEW_COUNT = 3

IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _next_review_at(review_count: int):
    interval = _REVIEW_INTERVALS_DAYS[min(review_count, len(_REVIEW_INTERVALS_DAYS) - 1)]
    return utcnow() + timedelta(days=interval)


def _item_public(doc: dict[str, Any]) -> dict[str, Any]:
    """向前端输出题目条目（去掉内部字段，时间序列化）。"""
    result = public_document(doc)
    result["id"] = doc["id"]
    result.setdefault("next_review_at", None)
    result.setdefault("source", "practice")
    result.setdefault("image_url", "")
    result.setdefault("options", None)
    result.setdefault("correct_answer", "")
    result.setdefault("analysis", "")
    return result


def _normalize_answer(answer: Any) -> str:
    return str(answer or "").strip().upper().replace("答案：", "").replace("答案:", "")


def _answer_matches(user_answer: Any, correct_answer: Any) -> bool:
    if not correct_answer:
        return False
    u = _normalize_answer(user_answer)
    c = _normalize_answer(correct_answer)
    return u == c or (len(u) == 1 and u in c)


@router.get("")
async def list_wrong_book(
    request: Request,
    status: str = Query(""),
    subject: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    where: dict[str, Any] = {"owner_id": owner_id}
    if status:
        where["status"] = status
    if subject:
        where["subject"] = subject
    total = await mongo.wrong_answers.count_documents(where)
    skip = (page - 1) * page_size
    cursor = mongo.wrong_answers.find(where).sort("updated_at", -1).skip(skip).limit(page_size)
    items = [_item_public(doc) async for doc in cursor]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201)
async def create_wrong_book(
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """新增题目（错题 / 上传题 / 手动录入）。可选字段：options/correct_answer/analysis/image_url/source。"""
    mongo = mongo_from(request)
    subject = str(body.get("subject", "")).strip()
    question_text = str(body.get("question_text", "")).strip()
    if not subject:
        raise HTTPException(status_code=422, detail="subject is required")
    if not question_text:
        raise HTTPException(status_code=422, detail="question_text is required")
    source = str(body.get("source", "manual")).strip()
    if source not in SOURCES:
        source = "manual"
    now = utcnow()
    item = {
        "id": new_id("wrong"),
        "owner_id": current_user["user_id"],
        "question_id": str(body.get("question_id", "")).strip(),
        "question_text": question_text,
        "subject": subject,
        "user_answer": str(body.get("user_answer", "")).strip(),
        "error_reason": str(body.get("error_reason", "其他")).strip() or "其他",
        "knowledge_points": list(body.get("knowledge_points", []) or []),
        "source": source,
        "image_url": str(body.get("image_url", "")).strip(),
        "options": body.get("options") if isinstance(body.get("options"), dict) else None,
        "correct_answer": str(body.get("correct_answer", "")).strip(),
        "analysis": str(body.get("analysis", "")).strip(),
        "status": "未掌握",
        "review_count": 0,
        "next_review_at": _next_review_at(0),
        "created_at": now,
        "updated_at": now,
    }
    await mongo.wrong_answers.insert_one(item)
    return _item_public(item)


@router.put("/{item_id}")
async def update_wrong_book(
    item_id: str,
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    existing = await mongo.wrong_answers.find_one({"id": item_id, "owner_id": owner_id})
    if existing is None:
        raise HTTPException(status_code=404, detail="wrong book item not found")

    update: dict[str, Any] = {"updated_at": utcnow()}
    # 状态流转
    if "status" in body and body["status"] in STATUSES:
        update["status"] = body["status"]
    # 复习一次：计数 +1，按艾宾浩斯排下次复习
    if body.get("action") == "review":
        update["review_count"] = int(existing.get("review_count", 0)) + 1
        update["status"] = "复习中"
        update["next_review_at"] = _next_review_at(update["review_count"])
    if "error_reason" in body and str(body.get("error_reason", "")).strip():
        update["error_reason"] = str(body["error_reason"]).strip()
    if "knowledge_points" in body:
        update["knowledge_points"] = list(body.get("knowledge_points", []) or [])
    if "user_answer" in body:
        update["user_answer"] = str(body.get("user_answer", "")).strip()
    if "question_text" in body and str(body.get("question_text", "")).strip():
        update["question_text"] = str(body["question_text"]).strip()
    if "correct_answer" in body:
        update["correct_answer"] = str(body.get("correct_answer", "")).strip()
    if "analysis" in body:
        update["analysis"] = str(body.get("analysis", "")).strip()
    if "options" in body:
        update["options"] = body["options"] if isinstance(body.get("options"), dict) else None
    if "image_url" in body:
        update["image_url"] = str(body.get("image_url", "")).strip()
    if "source" in body and str(body.get("source", "")).strip() in SOURCES:
        update["source"] = str(body["source"]).strip()

    await mongo.wrong_answers.update_one({"id": item_id}, {"$set": update})
    updated = await mongo.wrong_answers.find_one({"id": item_id})
    return _item_public(updated)


@router.delete("/{item_id}")
async def delete_wrong_book(
    item_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    result = await mongo.wrong_answers.delete_one(
        {"id": item_id, "owner_id": current_user["user_id"]}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="wrong book item not found")
    return {"ok": True}


@router.post("/{item_id}/analyze")
async def analyze_wrong_book(
    item_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """AI 错因分析：结合题目与作答给出错因归类、知识点与复习建议。

    未配置模型时降级为规则提示（source="rule"），保证功能可用。
    """
    mongo = mongo_from(request)
    item = await mongo.wrong_answers.find_one(
        {"id": item_id, "owner_id": current_user["user_id"]}
    )
    if item is None:
        raise HTTPException(status_code=404, detail="wrong book item not found")

    services = request.app.state.services
    model_client = getattr(services, "model_client", None) if services else None

    prompt = (
        f"你是考研辅导老师。请针对下面这道错题做错因诊断，只输出 JSON：\n"
        f'{{"error_reason":"更准确的错因归类", "knowledge_points":["关联知识点1","关联知识点2"], '
        f'"suggestion":"3 步以内的改进建议", "review_advice":"针对性的复习提示"}}\n\n'
        f"科目：{item.get('subject')}\n题目：{item.get('question_text')}\n"
        f"我的作答：{item.get('user_answer') or '（未记录）'}\n"
        f"当前错因：{item.get('error_reason')}"
    )

    if model_client is None:
        return {
            "source": "rule",
            "error_reason": item.get("error_reason"),
            "knowledge_points": [],
            "suggestion": "AI 分析未启用（未配置模型密钥）。可先按错因分类复习，或去问答大厅把题目发给助手获取解析。",
            "review_advice": "按艾宾浩斯节奏回看：第 1、3、7、14、30 天各复习一次。",
        }

    try:
        chunks = [
            chunk
            async for chunk in model_client.stream_text(
                [ChatMessage(role="user", content=prompt)], temperature=0.2
            )
        ]
        text = "".join(chunks).strip()
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
        start, end = text.find("{"), text.rfind("}")
        parsed: dict[str, Any] = {}
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                parsed = {}
        return {
            "source": "ai",
            "error_reason": parsed.get("error_reason") or item.get("error_reason"),
            "knowledge_points": parsed.get("knowledge_points") or [],
            "suggestion": parsed.get("suggestion") or text[:300],
            "review_advice": parsed.get("review_advice") or "按艾宾浩斯节奏回看。",
        }
    except Exception as exc:
        logger.warning("Wrong-book analysis failed: %s", exc)
        return {
            "source": "rule",
            "error_reason": item.get("error_reason"),
            "knowledge_points": [],
            "suggestion": "AI 分析暂时不可用，请稍后再试或去问答大厅提问。",
            "review_advice": "先按当前错因分类复习，重做一遍题目确认掌握。",
        }


@router.post("/recognize")
async def recognize_question(
    request: Request,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """上传题目图片，AI 识别题干并结构化（题干/选项/答案/解析），由用户确认后保存。

    未配置模型时降级返回 recognized=false，用户可手动填写。
    """
    mime = (file.content_type or "").lower()
    if mime not in IMAGE_MIME_TYPES:
        await file.close()
        raise HTTPException(status_code=415, detail="仅支持 JPG / PNG / WebP 图片")
    data = await file.read(settings.UPLOAD_MAX_BYTES + 1)
    await file.close()
    if len(data) > settings.UPLOAD_MAX_BYTES:
        raise HTTPException(status_code=413, detail="图片超过大小限制")
    if not data:
        raise HTTPException(status_code=400, detail="图片内容为空")

    services = services_from(request)
    model_client = getattr(services, "model_client", None) if services else None
    if model_client is None:
        return {"recognized": False, "message": "AI 识别未启用（未配置模型密钥），请手动填写题目。", "fields": {}}

    prompt = (
        "你是考研题目录入助手。请识别图片中的题目，只输出 JSON：\n"
        '{"subject":"科目（政治/英语/数学/专业课）", "question_text":"题干完整文本", '
        '"options":{"A":"选项A文本","B":"选项B文本","C":"选项C文本","D":"选项D文本"}, '
        '"correct_answer":"正确选项或答案（客观题填 A/B/C/D，主观题填答案要点）", '
        '"analysis":"简要解析"}\n'
        "要求：忠于原题，文字公式用 LaTeX 写法（如 $\\lim_{x\\to0}\\frac{\\sin x}{x}=1$）；"
        "无选项的主观题 options 用空对象 {}；识别不清的部分留空。"
    )
    data_url = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
    try:
        chunks = [
            chunk
            async for chunk in model_client.stream_text(
                [ChatMessage(role="user", content=[
                    ContentPart(type="text", text=prompt),
                    ContentPart(type="image_url", url=data_url),
                ])],
                temperature=0.1,
            )
        ]
        text = "".join(chunks).strip().strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
        start, end = text.find("{"), text.rfind("}")
        parsed: dict[str, Any] = {}
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                parsed = {}
        fields = {
            "subject": str(parsed.get("subject") or "").strip(),
            "question_text": str(parsed.get("question_text") or "").strip(),
            "options": parsed.get("options") if isinstance(parsed.get("options"), dict) else {},
            "correct_answer": str(parsed.get("correct_answer") or "").strip(),
            "analysis": str(parsed.get("analysis") or "").strip(),
        }
        return {
            "recognized": bool(fields["question_text"]),
            "message": "识别完成，请核对后保存" if fields["question_text"] else "未能识别出题干，请手动填写。",
            "fields": fields,
        }
    except Exception as exc:
        logger.warning("Recognize question failed: %s", exc)
        return {"recognized": False, "message": "AI 识别暂时不可用，请手动填写。", "fields": {}}


@router.post("/grade")
async def grade_private_questions(
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """判分一组「我的题目」，并自动流转复习状态：

    答对 → review_count+1、按艾宾浩斯排下次复习、达 3 次自动「已掌握」；
    答错 → 回到「未掌握」、下次复习重置为 1 天。
    """
    mongo = mongo_from(request)
    answers = body.get("answers") or []
    if not isinstance(answers, list) or not answers:
        raise HTTPException(status_code=422, detail="answers must be a non-empty list")
    owner_id = current_user["user_id"]
    results: list[dict[str, Any]] = []
    for entry in answers:
        item_id = str(entry.get("id", ""))
        user_answer = str(entry.get("answer", "")).strip()
        item = await mongo.wrong_answers.find_one({"id": item_id, "owner_id": owner_id})
        if item is None:
            raise HTTPException(status_code=404, detail=f"question not found: {item_id}")
        correct_answer = str(item.get("correct_answer") or "").strip()
        if not correct_answer:
            results.append({
                "id": item_id, "gradable": False,
                "message": "该题未填正确答案，无法自动判分",
            })
            continue

        correct = _answer_matches(user_answer, correct_answer)
        now = utcnow()
        review_count = int(item.get("review_count", 0))
        if correct:
            review_count += 1
            status = "已掌握" if review_count >= _MASTER_REVIEW_COUNT else "复习中"
            next_review_at = _next_review_at(review_count)
        else:
            status = "未掌握"
            review_count = 0
            next_review_at = _next_review_at(0)
        await mongo.wrong_answers.update_one(
            {"id": item_id, "owner_id": owner_id},
            {"$set": {
                "status": status, "review_count": review_count,
                "next_review_at": next_review_at, "updated_at": now,
            }},
        )
        results.append({
            "id": item_id,
            "gradable": True,
            "correct": correct,
            "correct_answer": correct_answer,
            "analysis": item.get("analysis") or "",
            "status": status,
            "review_count": review_count,
        })
    return {"results": results}
