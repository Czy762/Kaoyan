"""Recipe DB service: JSON-backed CRUD with blacklist management."""
from __future__ import annotations
import json
import uuid
import logging
import time
from typing import Optional
from pathlib import Path
from ..core.config import settings

logger = logging.getLogger(__name__)


_RECIPES_PATH = Path("/data/recipes.json")
_BLACKLIST_PATH = Path("/data/blacklist.json")

# 黑名单配置缓存：60 秒 TTL，避免每请求读磁盘
_BLACKLIST_CACHE = {"data": None, "loaded_at": 0.0}
_BLACKLIST_TTL = 60


def _ensure_paths():
    """确保数据目录和文件存在"""
    _RECIPES_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not _RECIPES_PATH.exists():
        _RECIPES_PATH.write_text("[]", encoding="utf-8")
    if not _BLACKLIST_PATH.exists():
        _BLACKLIST_PATH.write_text(json.dumps({
            "global_allergens": ["花生", "海鲜", "坚果", "鸡蛋", "牛奶", "大豆", "小麦"],
            "chronic_restrictions": {
                "高血压": ["咸菜", "腌制品", "味精", "高盐酱油"],
                "糖尿病": ["蔗糖", "葡萄糖", "蜂蜜", "甜点"],
                "痛风": ["啤酒", "动物内脏", "沙丁鱼", "浓肉汤"],
                "高血脂": ["肥肉", "动物油", "油炸食品"],
            }
        }, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_recipes() -> list[dict]:
    """加载菜谱数据"""
    _ensure_paths()
    try:
        with open(_RECIPES_PATH, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"Recipes JSON parsing error: {e}")
        return []


def _save_recipes(recipes: list[dict]) -> None:
    """保存菜谱数据"""
    try:
        with open(_RECIPES_PATH, "w", encoding="utf-8") as f:
            json.dump(recipes, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save recipes: {e}")
        raise


def _load_blacklist() -> dict:
    """加载黑名单配置"""
    _ensure_paths()
    try:
        with open(_BLACKLIST_PATH, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"Blacklist JSON parsing error: {e}")
        return {"global_allergens": [], "chronic_restrictions": {}}


def _save_blacklist(cfg: dict) -> None:
    """保存黑名单配置"""
    try:
        with open(_BLACKLIST_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save blacklist: {e}")
        raise


async def get_all_recipes(page: int = 1, page_size: int = 20) -> tuple[list[dict], int]:
    """获取所有菜谱（分页）"""
    recipes = _load_recipes()
    total = len(recipes)
    start = (page - 1) * page_size
    return recipes[start: start + page_size], total


async def get_recipe_by_id(recipe_id: str) -> Optional[dict]:
    """根据ID获取菜谱"""
    for r in _load_recipes():
        if r["id"] == recipe_id:
            return r
    return None


async def add_recipe(data: dict) -> str:
    """添加新菜谱"""
    recipes = _load_recipes()
    new_id = f"dish-{uuid.uuid4().hex[:8]}"
    record = {"id": new_id, "is_active": True, "created_at": _now_iso(), **data}
    recipes.append(record)
    _save_recipes(recipes)
    _rebuild_faiss(recipes)
    logger.info(f"Added recipe: {new_id}")
    return new_id


async def update_recipe(recipe_id: str, data: dict) -> bool:
    """更新菜谱"""
    recipes = _load_recipes()
    for i, r in enumerate(recipes):
        if r["id"] == recipe_id:
            recipes[i].update(data)
            _save_recipes(recipes)
            _rebuild_faiss(recipes)
            logger.info(f"Updated recipe: {recipe_id}")
            return True
    return False


async def delete_recipe(recipe_id: str) -> bool:
    """删除菜谱"""
    recipes = _load_recipes()
    before = len(recipes)
    recipes = [r for r in recipes if r["id"] != recipe_id]
    if len(recipes) == before:
        return False
    _save_recipes(recipes)
    _rebuild_faiss(recipes)
    logger.info(f"Deleted recipe: {recipe_id}")
    return True


async def bulk_import(recipes_data: list[dict]) -> int:
    """批量导入菜谱"""
    existing = _load_recipes()
    existing_ids = {r["id"] for r in existing}
    count = 0
    for r in recipes_data:
        rid = r.get("id") or f"dish-{uuid.uuid4().hex[:8]}"
        if rid not in existing_ids:
            existing.append({"is_active": True, "created_at": _now_iso(), **r})
            count += 1
    _save_recipes(existing)
    _rebuild_faiss(existing)
    logger.info(f"Imported {count} recipes")
    return count


async def search_recipes(
    keyword: str = "",
    cuisines: list[str] | None = None,
    categories: list[str] | None = None,
    suitable_for: list[str] | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """搜索菜谱"""
    recipes = _load_recipes()
    total = len(recipes)
    kw = keyword.strip().lower()
    if kw:
        recipes = [
            r for r in recipes
            if kw in r.get("name", "").lower()
            or any(kw in ing.lower() for ing in r.get("ingredients", []))
            or any(kw in tag.lower() for tag in r.get("tags", []))
        ]
    if cuisines:
        cs = [c.lower() for c in cuisines]
        recipes = [r for r in recipes if r.get("cuisine", "").lower() in cs]
    if categories:
        cats = [c.lower() for c in categories]
        recipes = [r for r in recipes if r.get("category", "").lower() in cats]
    if suitable_for:
        sf = [s.lower() for s in suitable_for]
        recipes = [r for r in recipes if any(s in sf for s in r.get("suitable_for", []))]
    total = len(recipes)
    start = (page - 1) * page_size
    return recipes[start: start + page_size], total


async def toggle_recipe_active(recipe_id: str) -> bool:
    """切换菜谱启用状态"""
    r = await get_recipe_by_id(recipe_id)
    if not r:
        return False
    return await update_recipe(recipe_id, {"is_active": not r["is_active"]})


async def get_blacklist_config() -> dict:
    """获取黑名单配置（带 60 秒缓存）"""
    global _BLACKLIST_CACHE
    now = time.time()
    if (_BLACKLIST_CACHE["data"] is None or 
        now - _BLACKLIST_CACHE["loaded_at"] > _BLACKLIST_TTL):
        _BLACKLIST_CACHE["data"] = _load_blacklist()
        _BLACKLIST_CACHE["loaded_at"] = now
    return _BLACKLIST_CACHE["data"]


async def save_blacklist_config(cfg: dict) -> None:
    """保存黑名单配置（清除缓存）"""
    _save_blacklist(cfg)
    _BLACKLIST_CACHE["data"] = None
    _BLACKLIST_CACHE["loaded_at"] = 0.0
    logger.info("Blacklist config updated, cache cleared")


def _rebuild_faiss(recipes: list[dict]) -> None:
    """重建 FAISS 索引"""
    from .faiss_indexer import get_faiss
    indexer = get_faiss()
    active = [r for r in recipes if r.get("is_active", True)]
    indexer.rebuild(active)


def _now_iso() -> str:
    """获取当前 ISO 时间"""
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def get_active_recipes() -> list[dict]:
    """获取所有启用的菜谱"""
    return [r for r in _load_recipes() if r.get("is_active", True)]


def get_all_recipes_raw() -> list[dict]:
    """获取所有菜谱（包含禁用的）"""
    return _load_recipes()
