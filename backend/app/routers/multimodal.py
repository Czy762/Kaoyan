"""Multi-modal router: food image recognition and recommendation."""
from __future__ import annotations
import json
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import Optional
import uuid
from pathlib import Path

from ..core.config import settings
from ..core.mongo_db import get_mongo
from ..schemas import SingleMealRequest, MealPlanOut
from .auth import get_current_user
from ..services.multimodal_service import get_multimodal_service
from ..services.rag_recommender import get_recommender
from ..services.recipe_db import get_blacklist_config

router = APIRouter(prefix="/api/multimodal", tags=["多模态"])


@router.post("/recognize")
async def recognize_food(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """Upload food image and recognize dishes."""
    upload_dir = Path("/tmp/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_ext = Path(file.filename).suffix if file.filename else ".jpg"
    file_path = upload_dir / f"{uuid.uuid4().hex[:8]}{file_ext}"

    contents = await file.read()
    with open(file_path, "wb") as f:
        f.write(contents)

    service = get_multimodal_service()
    result = await service.recognize_food_image(str(file_path))

    try:
        file_path.unlink()
    except Exception:
        pass

    return JSONResponse(content=result)


@router.post("/recommend")
async def recommend_by_image(
    file: UploadFile = File(...),
    profile_id: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user),
):
    """Upload food image and get personalized recommendations."""
    upload_dir = Path("/tmp/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_ext = Path(file.filename).suffix if file.filename else ".jpg"
    file_path = upload_dir / f"{uuid.uuid4().hex[:8]}{file_ext}"

    contents = await file.read()
    with open(file_path, "wb") as f:
        f.write(contents)

    profile = {}
    if profile_id:
        mongo = await get_mongo().__anext__()
        p = await mongo.profiles.find_one({"id": profile_id})
        if p:
            profile = {
                "id": p["id"],
                "name": p["name"],
                "age": p.get("age"),
                "sex": p.get("sex"),
                "chronic": p.get("chronic", []),
                "allergens": p.get("allergens", []),
                "preferences": p.get("preferences", {}),
                "nutrition_goals": p.get("nutrition_goals", {}),
            }

    service = get_multimodal_service()
    result = await service.recommend_by_image(str(file_path), profile)

    try:
        file_path.unlink()
    except Exception:
        pass

    return JSONResponse(content=result)


@router.post("/image-to-dish")
async def image_to_dish(
    dish_name: str = Form(...),
    style: str = Form("photorealistic"),
    current_user: dict = Depends(get_current_user),
):
    """Generate food image from dish name."""
    service = get_multimodal_service()
    image_path = await service.generate_food_image(dish_name, style)

    if image_path:
        return JSONResponse(content={"image_path": str(image_path), "dish_name": dish_name})
    else:
        return JSONResponse(content={
            "message": "图片生成功能需要额外配置 Agnes Image API",
            "dish_name": dish_name,
            "style": style
        })
