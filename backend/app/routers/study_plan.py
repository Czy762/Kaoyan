"""备考计划 API：结构化生成、保存、任务勾选与进度（考研主题）。"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request

from ..services.study_planner import _PHASES, build_plan
from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/study-plans", tags=["备考计划"])

_ALL_SUBJECTS = ("数学", "英语", "政治", "专业课")


def _normalize_subjects(subjects: list[str] | None) -> list[str]:
    cleaned = [s for s in (subjects or []) if s in _ALL_SUBJECTS]
    return cleaned or list(_ALL_SUBJECTS)


def _normalize_phase_months(value: dict[str, int] | None) -> dict[str, int]:
    result: dict[str, int] = {}
    for phase in _PHASES:
        raw = (value or {}).get(phase)
        try:
            months = max(1, min(24, int(raw)))
        except (TypeError, ValueError):
            months = {"基础": 2, "强化": 3, "冲刺": 1}[phase]
        result[phase] = months
    return result


def _recalc_progress(tasks: list[dict[str, Any]]) -> float:
    if not tasks:
        return 0
    done = sum(1 for task in tasks if task.get("done"))
    return round(done / len(tasks) * 100, 1)


def _plan_public(doc: dict[str, Any]) -> dict[str, Any]:
    result = public_document(doc)
    result["id"] = doc["id"]
    result.setdefault("progress", _recalc_progress(doc.get("tasks", [])))
    return result


@router.post("/generate")
async def generate_plan(
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """按参数生成结构化计划（不落库，供前端预览）。"""
    subjects = _normalize_subjects(body.get("subjects"))
    daily_hours = float(body.get("daily_hours", 6) or 6)
    daily_hours = max(0.5, min(24, daily_hours))
    phase_months = _normalize_phase_months(body.get("phase_months"))

    tasks = build_plan(subjects=tuple(subjects), daily_hours=daily_hours, phase_months=phase_months)
    # 生成稳定任务 key
    for index, task in enumerate(tasks):
        task["key"] = f"{task['phase']}-{task['subject']}-{index}"
        task["done"] = False
    return {
        "tasks": tasks,
        "subjects": subjects,
        "daily_hours": daily_hours,
        "phase_months": phase_months,
        "total": len(tasks),
    }


@router.post("", status_code=201)
async def save_plan(
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """保存一份备考计划（含已生成任务与进度）。"""
    mongo = mongo_from(request)
    subjects = _normalize_subjects(body.get("subjects"))
    daily_hours = float(body.get("daily_hours", 6) or 6)
    phase_months = _normalize_phase_months(body.get("phase_months"))
    raw_tasks = body.get("tasks") or []
    if not raw_tasks:
        raw_tasks = build_plan(subjects=tuple(subjects), daily_hours=daily_hours, phase_months=phase_months)
    tasks: list[dict[str, Any]] = []
    for index, task in enumerate(raw_tasks):
        tasks.append({
            "key": str(task.get("key") or f"{task.get('phase', '基础')}-{task.get('subject', '')}-{index}"),
            "phase": task.get("phase", "基础"),
            "subject": task.get("subject", ""),
            "task": task.get("task", ""),
            "done": bool(task.get("done", False)),
        })

    now = utcnow()
    document = {
        "id": new_id("plan"),
        "owner_id": current_user["user_id"],
        "title": str(body.get("title", "")).strip() or "我的备考计划",
        "subjects": subjects,
        "daily_hours": daily_hours,
        "phase_months": phase_months,
        "tasks": tasks,
        "progress": _recalc_progress(tasks),
        "created_at": now,
        "updated_at": now,
    }
    await mongo.study_plans.insert_one(document)
    return _plan_public(document)


@router.get("")
async def list_plans(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    where = {"owner_id": current_user["user_id"]}
    total = await mongo.study_plans.count_documents(where)
    cursor = (
        mongo.study_plans.find(where)
        .sort("updated_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    items = [_plan_public(doc) async for doc in cursor]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{plan_id}")
async def get_plan(
    plan_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    doc = await mongo.study_plans.find_one({"id": plan_id, "owner_id": current_user["user_id"]})
    if doc is None:
        raise HTTPException(status_code=404, detail="plan not found")
    return _plan_public(doc)


@router.put("/{plan_id}")
async def update_plan(
    plan_id: str,
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """更新计划：勾选任务完成状态（done）后自动重算进度，可更新标题/时长。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    doc = await mongo.study_plans.find_one({"id": plan_id, "owner_id": owner_id})
    if doc is None:
        raise HTTPException(status_code=404, detail="plan not found")

    tasks: list[dict[str, Any]] = []
    if "tasks" in body:
        by_key = {str(task.get("key")): task for task in doc.get("tasks", [])}
        for raw in body["tasks"]:
            key = str(raw.get("key"))
            previous = by_key.get(key, {})
            tasks.append({
                "key": key,
                "phase": raw.get("phase") or previous.get("phase", "基础"),
                "subject": raw.get("subject") or previous.get("subject", ""),
                "task": raw.get("task") or previous.get("task", ""),
                "done": bool(raw.get("done", previous.get("done", False))),
            })
    else:
        tasks = doc.get("tasks", [])

    update: dict[str, Any] = {"tasks": tasks, "progress": _recalc_progress(tasks), "updated_at": utcnow()}
    if "title" in body and str(body.get("title", "")).strip():
        update["title"] = str(body["title"]).strip()
    if "daily_hours" in body:
        update["daily_hours"] = max(0.5, min(24, float(body.get("daily_hours", 6) or 6)))
    if "subjects" in body:
        update["subjects"] = _normalize_subjects(body.get("subjects"))

    await mongo.study_plans.update_one({"id": plan_id}, {"$set": update})
    updated = await mongo.study_plans.find_one({"id": plan_id})
    return _plan_public(updated)


@router.delete("/{plan_id}")
async def delete_plan(
    plan_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    mongo = mongo_from(request)
    result = await mongo.study_plans.delete_one({"id": plan_id, "owner_id": current_user["user_id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="plan not found")
    return {"ok": True}
