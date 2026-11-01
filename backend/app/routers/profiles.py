"""备考档案 API：目标院校 / 目标专业 / 薄弱科目 / 每日时长等个性化备考信息。

档案按 owner_id 严格隔离；每个用户有一个懒创建的默认档案（id = owner_id），
问答大厅与记忆系统以此为锚点，保证记忆数据天然按用户隔离。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .auth import get_current_user
from .runtime_common import mongo_from, new_id, public_document, utcnow

router = APIRouter(prefix="/api/profiles", tags=["备考档案"])

# preferences 中可识别的备考字段
_PREFERENCE_KEYS = ("target_school", "target_major", "weak_subjects", "daily_hours")


def _preferences_from(body: dict[str, Any]) -> dict[str, Any]:
    prefs: dict[str, Any] = {}
    school = str(body.get("target_school", "")).strip()
    if school:
        prefs["target_school"] = school
    major = str(body.get("target_major", "")).strip()
    if major:
        prefs["target_major"] = major
    weak = body.get("weak_subjects")
    if isinstance(weak, list):
        cleaned = [str(s).strip() for s in weak if str(s).strip()]
        if cleaned:
            prefs["weak_subjects"] = cleaned
    daily = body.get("daily_hours")
    if daily is not None:
        try:
            hours = float(daily)
            if hours > 0:
                prefs["daily_hours"] = min(hours, 24)
        except (TypeError, ValueError):
            pass
    return prefs


def _profile_public(doc: dict[str, Any]) -> dict[str, Any]:
    result = public_document(doc)
    result["id"] = doc["id"]
    result.setdefault("preferences", {})
    result.setdefault("notes", "")
    result.setdefault("is_default", False)
    return result


def _normalize_name(body: dict[str, Any]) -> str:
    name = str(body.get("name", "")).strip()
    return name[:50] or "未命名档案"


async def _ensure_default_profile(mongo: Any, owner_id: str) -> dict[str, Any]:
    """懒创建默认档案（id = owner_id），保证记忆/对话有稳定的隔离锚点。"""
    existing = await mongo.profiles.find_one({"id": owner_id, "owner_id": owner_id})
    if existing is not None:
        return existing
    now = utcnow()
    default = {
        "id": owner_id,
        "owner_id": owner_id,
        "name": "默认备考档案",
        "is_default": True,
        "preferences": {},
        "notes": "",
        "created_at": now,
        "updated_at": now,
    }
    await mongo.profiles.update_one(
        {"id": owner_id, "owner_id": owner_id},
        {"$setOnInsert": default},
        upsert=True,
    )
    return default


async def _require_profile(mongo: Any, profile_id: str, owner_id: str) -> dict[str, Any]:
    doc = await mongo.profiles.find_one({"id": profile_id, "owner_id": owner_id})
    if doc is None:
        raise HTTPException(status_code=404, detail="profile not found")
    return doc


@router.get("")
async def list_profiles(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """列出当前用户的备考档案；无档案时自动创建默认档案。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _ensure_default_profile(mongo, owner_id)
    cursor = mongo.profiles.find({"owner_id": owner_id}).sort("updated_at", -1)
    items = [_profile_public(doc) async for doc in cursor]
    return {"items": items, "total": len(items)}


@router.post("", status_code=201)
async def create_profile(
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """创建一份新的备考档案（默认档案懒创建，不可重复创建）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    name = _normalize_name(body)
    prefs = _preferences_from(body)
    now = utcnow()
    doc = {
        "id": new_id("profile"),
        "owner_id": owner_id,
        "name": name,
        "is_default": False,
        "preferences": prefs,
        "notes": str(body.get("notes", "")).strip()[:500],
        "created_at": now,
        "updated_at": now,
    }
    await mongo.profiles.insert_one(doc)
    return _profile_public(doc)


@router.put("/{profile_id}")
async def update_profile(
    profile_id: str,
    request: Request,
    body: dict = Body(...),
    current_user: dict = Depends(get_current_user),
):
    """更新备考档案（支持局部更新：传哪个字段更新哪个）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    doc = await _require_profile(mongo, profile_id, owner_id)

    update: dict[str, Any] = {"updated_at": utcnow()}
    if "name" in body and str(body.get("name", "")).strip():
        update["name"] = _normalize_name(body)
    if any(key in body for key in _PREFERENCE_KEYS):
        merged = dict(doc.get("preferences", {}))
        merged.update(_preferences_from(body))
        update["preferences"] = merged
    if "notes" in body:
        update["notes"] = str(body.get("notes", "")).strip()[:500]

    await mongo.profiles.update_one({"id": profile_id, "owner_id": owner_id}, {"$set": update})
    updated = await mongo.profiles.find_one({"id": profile_id, "owner_id": owner_id})
    return _profile_public(updated)


@router.delete("/{profile_id}")
async def delete_profile(
    profile_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """删除备考档案。默认档案不可删除（它是记忆隔离的锚点）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    doc = await _require_profile(mongo, profile_id, owner_id)
    if doc.get("is_default") or profile_id == owner_id:
        raise HTTPException(status_code=400, detail="默认档案不可删除")
    await mongo.profiles.delete_one({"id": profile_id, "owner_id": owner_id})
    return {"ok": True}
