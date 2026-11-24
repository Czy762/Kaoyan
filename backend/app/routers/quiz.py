"""智能出题 API：QuizAgent 生成练习题（单选/判断），服务端判分，错题回流。

生成走 RAG 出题智能体（agents.quiz_agent.QuizAgent）；
LLM 不可用 / 检索无证据 / 校验失败时自动降级内置题库 exercise_bank，
并保证「答案不下发、判分在服务端」与既有练习接口一致。
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from ..agents.quiz_agent import SUBJECTS as QUIZ_SUBJECTS
from ..agents.quiz_agent import QuizAgent, QuizGenerationError
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, services_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/quiz", tags=["智能出题"])

# 艾宾浩斯首_interval，与错题本保持一致（错题本模块私有函数，这里复制一份避免耦合）
_FIRST_REVIEW_DAYS = 1


def _next_review_at(review_count: int):
    from datetime import timedelta

    return utcnow() + timedelta(days=_FIRST_REVIEW_DAYS * (review_count + 1))


async def _generate_via_agent(services: Any, body: dict, owner_id: str | None = None) -> dict[str, Any]:
    client = getattr(services, "model_client", None)
    if client is None:
        raise QuizGenerationError("LLM 客户端不可用")
    agent = QuizAgent(client)
    return await agent.generate(
        subject=str(body.get("subject", "")).strip(),
        topic=str(body.get("topic", "")).strip(),
        difficulty=max(1, min(int(body.get("difficulty", 2) or 2), 3)),
        count=max(1, min(int(body.get("count", 5) or 5), 10)),
        types=body.get("types") or ["single", "judge"],
        owner_id=owner_id,
    )


def _fallback_from_bank(subject: str, count: int) -> dict[str, Any]:
    """降级：内置经典题库（离线可用，无溯源）。"""
    from ..services.exercise_bank import draw_questions

    raw = draw_questions(subject, count)
    questions = []
    for item in raw:
        questions.append({
            "question_type": item.get("question_type", "单选题"),
            "stem": item.get("stem", ""),
            "options": item.get("options", {}),
            "answer": item.get("answer", ""),
            "analysis": item.get("analysis", ""),
            "knowledge_points": item.get("knowledge_points", []),
            "difficulty": int(item.get("difficulty", 2) or 2),
            "source_title": "",
            "source_page": 0,
        })
    return {"subject": subject, "questions": questions, "evidence": [], "warnings": ["已降级到内置经典题库"]}


def _question_public(q: dict[str, Any], index: int) -> dict[str, Any]:
    """下发题目：剥离答案与解析（判分在服务端进行）。"""
    return {
        "question_id": q.get("question_id") or f"q-{index + 1}",
        "question_type": q.get("question_type", "单选题"),
        "stem": q.get("stem", ""),
        "options": q.get("options", {}),
        "knowledge_points": q.get("knowledge_points", []),
        "difficulty": q.get("difficulty", 2),
        "source_title": q.get("source_title", ""),
        "source_page": int(q.get("source_page", 0) or 0),
    }


@router.post("/generate")
async def generate_quiz(
    request: Request,
    body: dict = Body(...),
    _current_user: dict = Depends(get_current_user),
):
    """按科目/考点/难度生成练习题（来源：AI 出题 或 降级内置题库）。"""
    subject = str(body.get("subject", "")).strip()
    if subject not in QUIZ_SUBJECTS:
        raise HTTPException(status_code=422, detail=f"subject must be one of {list(QUIZ_SUBJECTS)}")
    count = max(1, min(int(body.get("count", 5) or 5), 10))

    services = services_from(request)
    warnings: list[str] = []
    source = "ai"
    try:
        generated = await _generate_via_agent(services, body, owner_id=_current_user.get("user_id", ""))
    except QuizGenerationError as exc:
        logger.warning("QuizAgent 降级到内置题库: %s", exc)
        warnings.append(f"智能出题不可用（{exc}），已使用内置经典题库")
        source = "bank"
        generated = _fallback_from_bank(subject, count)
    except Exception as exc:  # LLM 网络/超时等未知异常同样降级
        logger.warning("QuizAgent 异常降级: %s", type(exc).__name__, exc_info=exc)
        warnings.append("智能出题服务异常，已使用内置经典题库")
        source = "bank"
        generated = _fallback_from_bank(subject, count)

    questions = generated.get("questions", [])
    if not questions:
        raise HTTPException(status_code=502, detail="未能生成题目，请稍后重试")
    warnings.extend(generated.get("warnings", []))

    mongo = mongo_from(request)
    for index, q in enumerate(questions):
        q["question_id"] = f"quiz-{new_id('q')}"
    session = {
        "id": new_id("qs"),
        "owner_id": _current_user["user_id"],
        "subject": subject,
        "source": source,
        "topic": str(body.get("topic", "")).strip(),
        "questions": questions,
        "graded": False,
        "created_at": utcnow(),
    }
    await mongo.named("quiz_sessions").insert_one(session)

    return {
        "session_id": session["id"],
        "source": source,
        "subject": subject,
        "count": len(questions),
        "questions": [_question_public(q, i) for i, q in enumerate(questions)],
        "evidence": generated.get("evidence", []),
        "warnings": warnings,
    }


@router.post("/grade")
async def grade_quiz(
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """判分一次出题会话；答错题目可回流错题本（source=practice）。"""
    session_id = str(body.get("session_id", "")).strip()
    answers = body.get("answers") or []
    save_wrong = bool(body.get("save_wrong", True))
    if not session_id:
        raise HTTPException(status_code=422, detail="session_id is required")
    if not isinstance(answers, list) or not answers:
        raise HTTPException(status_code=422, detail="answers must be a non-empty list")

    mongo = mongo_from(request)
    collection = mongo.named("quiz_sessions")
    session = await collection.find_one({"id": session_id, "owner_id": current_user["user_id"]})
    if not session:
        raise HTTPException(status_code=404, detail="quiz session not found")

    by_id = {q["question_id"]: q for q in session.get("questions", [])}
    results: list[dict[str, Any]] = []
    wrong_items: list[dict[str, Any]] = []
    for entry in answers:
        qid = str(entry.get("question_id", ""))
        q = by_id.get(qid)
        if not q:
            raise HTTPException(status_code=404, detail=f"question not found in session: {qid}")
        user_answer = str(entry.get("answer", "")).strip()
        correct = user_answer.upper() == str(q.get("answer", "")).strip().upper()
        results.append({
            "question_id": qid,
            "stem": q.get("stem", ""),
            "question_type": q.get("question_type", "单选题"),
            "user_answer": user_answer,
            "correct": correct,
            "correct_answer": q.get("answer", ""),
            "analysis": q.get("analysis", ""),
            "knowledge_points": q.get("knowledge_points", []),
            "source_title": q.get("source_title", ""),
            "source_page": int(q.get("source_page", 0) or 0),
        })
        if not correct:
            wrong_items.append(q)

    correct_count = sum(1 for r in results if r["correct"])

    saved_wrong = 0
    if save_wrong and wrong_items and not session.get("graded"):
        now = utcnow()
        await mongo.wrong_answers.insert_many([
            {
                "id": new_id("wrong"),
                "owner_id": current_user["user_id"],
                "question_id": q.get("question_id", ""),
                "question_text": q.get("stem", ""),
                "subject": session.get("subject", ""),
                "user_answer": "",
                "error_reason": "其他",
                "knowledge_points": q.get("knowledge_points", []),
                "source": "practice",
                "image_url": "",
                "options": q.get("options") if isinstance(q.get("options"), dict) else None,
                "correct_answer": q.get("answer", ""),
                "analysis": q.get("analysis", ""),
                "status": "未掌握",
                "review_count": 0,
                "next_review_at": _next_review_at(0),
                "created_at": now,
                "updated_at": now,
            }
            for q in wrong_items
        ])
        saved_wrong = len(wrong_items)

    await collection.update_one({"id": session_id}, {"$set": {"graded": True}})

    return {
        "total": len(results),
        "correct": correct_count,
        "score": round(correct_count / len(results) * 100, 1) if results else 0,
        "results": results,
        "saved_wrong": saved_wrong,
        "source": session.get("source", "ai"),
    }
