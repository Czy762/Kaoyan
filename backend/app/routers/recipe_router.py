"""Recipe router: CRUD, search, import/export, blacklist config."""
from __future__ import annotations
import json
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from ..core.config import settings
from ..core.db import get_db
from ..schemas import (
    RecipeCreate, RecipeUpdate, RecipeOut, RecipeFilterRequest,
    RecipeListResponse, BlacklistConfig,
)
from ..services.recipe_db import (
    get_all_recipes, get_recipe_by_id, add_recipe, update_recipe,
    delete_recipe, bulk_import, search_recipes, get_blacklist_config, save_blacklist_config,
)
from .auth import get_current_user, require_admin

router = APIRouter(prefix="/api/recipes", tags=["菜谱管理"])


def _recipe_out(record: dict) -> RecipeOut:
    """Translate the persistence identifier at the canonical API boundary."""
    payload = dict(record)
    payload["recipe_id"] = payload.pop("id")
    return RecipeOut.model_validate(payload)


@router.get("", response_model=RecipeListResponse)
async def list_recipes(
    keyword: str = Query(""),
    cuisines: str = Query(""),
    categories: str = Query(""),
    suitable_for: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _user: dict = Depends(get_current_user),
):
    cuisine_list = [c.strip() for c in cuisines.split(",") if c.strip()] if cuisines else []
    category_list = [c.strip() for c in categories.split(",") if c.strip()] if categories else []
    sf_list = [s.strip() for s in suitable_for.split(",") if s.strip()] if suitable_for else []
    items, total = await search_recipes(
        keyword=keyword, cuisines=cuisine_list, categories=category_list,
        suitable_for=sf_list, page=page, page_size=page_size,
    )
    return RecipeListResponse(
        items=[_recipe_out(r) for r in items],
        total=total, page=page, page_size=page_size,
    )


@router.get("/stats")
async def get_recipe_stats(_user: dict = Depends(get_current_user)):
    from ..services.recipe_db import get_all_recipes_raw
    recipes = get_all_recipes_raw()
    from collections import Counter
    cuisine_counts = Counter(r.get("cuisine", "") for r in recipes)
    category_counts = Counter(r.get("category", "") for r in recipes)
    active_count = sum(1 for r in recipes if r.get("is_active", True))
    return {
        "total_recipes": len(recipes),
        "active_recipes": active_count,
        "cuisine_distribution": dict(cuisine_counts),
        "category_distribution": dict(category_counts),
    }


@router.get("/blacklist", response_model=BlacklistConfig)
async def get_blacklist(_admin: dict = Depends(require_admin)):
    return BlacklistConfig(**await get_blacklist_config())


@router.post("/blacklist")
async def save_blacklist(
    body: BlacklistConfig, _admin: dict = Depends(require_admin),
):
    await save_blacklist_config(body.model_dump())
    return {"ok": True}


@router.get("/{recipe_id}", response_model=RecipeOut)
async def get_recipe(recipe_id: str, _user: dict = Depends(get_current_user)):
    r = await get_recipe_by_id(recipe_id)
    if not r:
        raise HTTPException(status_code=404, detail="菜谱不存在")
    return _recipe_out(r)


@router.post("", response_model=RecipeOut)
async def create_recipe(
    body: RecipeCreate, _admin: dict = Depends(require_admin),
):
    new_id = await add_recipe(body.model_dump())
    return RecipeOut(recipe_id=new_id, **body.model_dump())


@router.put("/{recipe_id}", response_model=RecipeOut)
async def update_recipe_route(
    recipe_id: str, body: RecipeUpdate, _admin: dict = Depends(require_admin),
):
    existed = await get_recipe_by_id(recipe_id)
    if not existed:
        raise HTTPException(status_code=404, detail="菜谱不存在")
    update_data = body.model_dump(exclude_unset=True)
    await update_recipe(recipe_id, update_data)
    updated = await get_recipe_by_id(recipe_id)
    return _recipe_out(updated)


@router.delete("/{recipe_id}")
async def delete_recipe_route(
    recipe_id: str, _admin: dict = Depends(require_admin),
):
    ok = await delete_recipe(recipe_id)
    if not ok:
        raise HTTPException(status_code=404, detail="菜谱不存在")
    return {"ok": True}


@router.post("/toggle-active/{recipe_id}")
async def toggle_recipe_active(
    recipe_id: str, _admin: dict = Depends(require_admin),
):
    from ..services.recipe_db import toggle_recipe_active as toggle
    existed = await get_recipe_by_id(recipe_id)
    if not existed:
        raise HTTPException(status_code=404, detail="菜谱不存在")
    await toggle(recipe_id)
    updated = await get_recipe_by_id(recipe_id)
    return _recipe_out(updated)


@router.post("/import")
async def import_recipes(
    file: UploadFile = File(...), _admin: dict = Depends(require_admin),
):
    content = await file.read()
    try:
        recipes = json.loads(content.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="文件格式错误，请上传JSON")
    if not isinstance(recipes, list):
        recipes = [recipes]
    count = await bulk_import(recipes)
    return {"ok": True, "imported": count, "total": len(recipes)}


@router.get("/export")
async def export_recipes(_user: dict = Depends(get_current_user)):
    from ..services.recipe_db import get_all_recipes_raw
    return [_recipe_out(recipe) for recipe in get_all_recipes_raw()]
