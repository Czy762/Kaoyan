"""Shared runtime helpers for owner-scoped Mongo APIs."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex}"


def services_from(request: Request):
    services = getattr(request.app.state, "services", None)
    if services is None:
        raise HTTPException(status_code=503, detail="runtime services unavailable")
    return services


def mongo_from(request: Request):
    mongo = services_from(request).mongo
    if mongo.client is None:
        raise HTTPException(status_code=503, detail="MongoDB unavailable")
    return mongo


def public_document(document: dict[str, Any] | None) -> dict[str, Any] | None:
    if document is None:
        return None
    result: dict[str, Any] = {}
    for key, value in document.items():
        if key == "_id":
            continue
        if isinstance(value, datetime):
            result[key] = value.isoformat()
        elif isinstance(value, list):
            result[key] = [public_document(item) if isinstance(item, dict) else item for item in value]
        elif isinstance(value, dict):
            result[key] = public_document(value)
        else:
            result[key] = value
    return result


async def require_owned_profile(mongo, profile_id: str, owner_id: str) -> dict[str, Any]:
    profile = await mongo.profiles.find_one({"id": profile_id, "owner_id": owner_id})
    if profile is None:
        raise HTTPException(status_code=404, detail="profile not found")
    return profile


async def require_owned(mongo, collection_name: str, object_id: str, owner_id: str) -> dict[str, Any]:
    document = await mongo.named(collection_name).find_one({"id": object_id, "owner_id": owner_id})
    if document is None:
        raise HTTPException(status_code=404, detail=f"{collection_name.rstrip('s')} not found")
    return document
