"""学习记忆 API：候选记忆确认 / 拒绝、已确认记忆查看与删除。

记忆按「备考档案」归属（档案按 owner 隔离），普通用户只能操作自己的记忆。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .auth import get_current_user
from .runtime_common import mongo_from, utcnow

router = APIRouter(prefix="/api/memory", tags=["学习记忆"])

_STATUS_VALUES = {"candidate", "proposed", "confirmed", "rejected"}


def _memory_public(doc: dict[str, Any]) -> dict[str, Any]:
    """MongoDB 记忆文档 -> 对外结构（直接取值，不经过严格模型校验，容忍额外字段）。"""
    observed = doc.get("observed_at")
    if isinstance(observed, datetime):
        observed = observed.isoformat()
    return {
        "memory_id": doc.get("memory_id", ""),
        "profile_id": doc.get("profile_id", ""),
        "kind": doc.get("kind", ""),
        "content": doc.get("content", ""),
        "structured_value": doc.get("structured_value") or {},
        "source_type": doc.get("source_type", ""),
        "source_ref": doc.get("source_ref", ""),
        "observed_at": observed or "",
        "confidence": doc.get("confidence", 0),
        "confirmation_status": doc.get("confirmation_status", ""),
    }


async def _owned_profile_ids(mongo: Any, owner_id: str) -> set[str]:
    """当前用户可访问的档案 id 集合（默认档案 id = owner_id，无需单独建档）。"""
    ids = {owner_id}
    async for doc in mongo.profiles.find({"owner_id": owner_id}, {"id": 1}):
        if doc.get("id"):
            ids.add(doc["id"])
    return ids


async def _require_owned_memory(mongo: Any, memory_id: str, owner_id: str) -> dict[str, Any]:
    owned_ids = await _owned_profile_ids(mongo, owner_id)
    doc = await mongo.memory_items.find_one({
        "memory_id": memory_id,
        "profile_id": {"$in": list(owned_ids)},
    })
    if doc is None:
        raise HTTPException(status_code=404, detail="memory item not found")
    return doc


@router.get("")
async def list_memory(
    request: Request,
    status: str = Query("", description="candidate/proposed/confirmed/rejected，空=全部"),
    current_user: dict = Depends(get_current_user),
):
    """列出当前用户的全部记忆（按档案归属隔离）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    owned_ids = await _owned_profile_ids(mongo, owner_id)
    where: dict[str, Any] = {
        "profile_id": {"$in": list(owned_ids)},
        "document_type": {"$ne": "promotion_proposal"},
    }
    if status and status in _STATUS_VALUES:
        where["confirmation_status"] = status
    cursor = mongo.memory_items.find(where).sort("observed_at", -1).limit(500)
    items = [_memory_public(doc) async for doc in cursor]
    return {"items": items, "total": len(items)}


@router.post("/{memory_id}/confirm")
async def confirm_memory(
    memory_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """确认候选记忆 → 进入长期记忆（助手后续回答会使用）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _require_owned_memory(mongo, memory_id, owner_id)
    await mongo.memory_items.update_one(
        {"memory_id": memory_id},
        {"$set": {"confirmation_status": "confirmed", "updated_at": utcnow()}},
    )
    return {"ok": True, "memory_id": memory_id, "confirmation_status": "confirmed"}


@router.post("/{memory_id}/reject")
async def reject_memory(
    memory_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """拒绝候选记忆（标记 rejected，不再进入长期记忆）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _require_owned_memory(mongo, memory_id, owner_id)
    await mongo.memory_items.update_one(
        {"memory_id": memory_id},
        {"$set": {"confirmation_status": "rejected", "updated_at": utcnow()}},
    )
    return {"ok": True, "memory_id": memory_id, "confirmation_status": "rejected"}


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """删除一条记忆。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]
    await _require_owned_memory(mongo, memory_id, owner_id)
    await mongo.memory_items.delete_one({"memory_id": memory_id})
    return {"ok": True}
