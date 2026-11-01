"""练习出题 API：抽题与判分（客观题），答错可联动加入错题本。"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from ..services.exercise_bank import SUBJECTS, draw_questions, grade_answer
from .auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/exercises", tags=["练习出题"])


@router.post("/generate")
async def generate_exercises(
    body: dict = Body(...),
    _current_user: dict = Depends(get_current_user),
):
    """按科目与数量抽题（不返回答案，判分在提交时进行）。"""
    subject = str(body.get("subject", "")).strip()
    count = int(body.get("count", 5) or 5)
    count = max(1, min(count, 20))
    if subject not in SUBJECTS:
        raise HTTPException(status_code=422, detail=f"subject must be one of {list(SUBJECTS)}")
    questions = draw_questions(subject, count, seed=body.get("seed"))
    return {
        "subject": subject,
        "count": len(questions),
        "questions": questions,
    }


@router.post("/grade")
async def grade_exercises(
    body: dict = Body(...),
    _current_user: dict = Depends(get_current_user),
):
    """判分一组作答，返回逐题结果（含答案与解析）。"""
    answers = body.get("answers") or []
    if not isinstance(answers, list) or not answers:
        raise HTTPException(status_code=422, detail="answers must be a non-empty list")
    results: list[dict[str, Any]] = []
    for entry in answers:
        question_id = str(entry.get("question_id", ""))
        result = grade_answer(question_id, str(entry.get("answer", "")))
        if result is None:
            raise HTTPException(status_code=404, detail=f"question not found: {question_id}")
        results.append(result)
    correct = sum(1 for result in results if result["correct"])
    return {
        "total": len(results),
        "correct": correct,
        "score": round(correct / len(results) * 100, 1) if results else 0,
        "results": results,
    }
