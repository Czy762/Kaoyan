"""个人数据导出（隐私保护：支持数据导出与删除）。

导出当前用户的备考档案、学习记忆、错题本、学习计划与对话记录，
供用户留存或迁移；下载按钮仅本人可见。
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .auth import get_current_user
from .runtime_common import mongo_from, public_document, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("/my-data")
async def export_my_data(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """导出当前用户全部个人数据（JSON 附件下载）。"""
    mongo = mongo_from(request)
    owner_id = current_user["user_id"]

    bundles: dict[str, list] = {}
    for name, collection, extra_filter in (
        ("profiles", mongo.profiles, {}),
        ("memory_items", mongo.memory_items, {}),
        ("wrong_answers", mongo.wrong_answers, {}),
        ("study_plans", mongo.study_plans, {}),
        ("conversations", mongo.conversations, {"deleted_at": {"$exists": False}}),
    ):
        query = {"owner_id": owner_id, **extra_filter}
        try:
            cursor = collection.find(query, {"_id": 0})
            bundles[name] = [public_document(doc) async for doc in cursor]
        except Exception as exc:
            logger.warning("导出 %s 失败: %s", name, exc)
            bundles[name] = []

    payload = {
        "exported_at": utcnow().isoformat(),
        "user_id": owner_id,
        "app": "考研智学助手",
        "data": bundles,
    }
    return JSONResponse(
        payload,
        headers={
            "Content-Disposition": f'attachment; filename="kaoyan-my-data-{owner_id.split("-")[-1]}.json"',
        },
    )
