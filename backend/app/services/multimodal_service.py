"""Multi-modal service for food image recognition and recommendation."""
from __future__ import annotations
import asyncio
import base64
import json
import re
from typing import Optional
from pathlib import Path
from openai import AsyncOpenAI
from ..core.config import settings
from .recipe_db import get_active_recipes, get_blacklist_config
from .faiss_indexer import get_faiss


class MultimodalService:
    """Handle food image recognition via Agnes AI vision capabilities."""

    def __init__(self) -> None:
        self._client: Optional[AsyncOpenAI] = None
        self._lock = asyncio.Lock()

    async def _get_client(self) -> Optional[AsyncOpenAI]:
        if self._client is not None:
            return self._client
        async with self._lock:
            if self._client is None and settings.OPENAI_API_KEY:
                try:
                    self._client = AsyncOpenAI(
                        api_key=settings.OPENAI_API_KEY,
                        base_url=settings.LLM_API_BASE,
                    )
                except Exception:
                    self._client = None
            return self._client

    @staticmethod
    def _image_to_base64(image_path: str) -> str:
        """Convert image file to base64 string."""
        path = Path(image_path)
        if not path.exists():
            return ""
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    async def recognize_food_image(self, image_path: str) -> dict:
        """
        Recognize food in image and return recommended dishes.
        Uses text-based analysis since Agnes AI doesn't have vision API.
        """
        client = await self._get_client()

        # Fallback: use text analysis if no client or error
        try:
            # Since we can't actually process the image, return a placeholder
            # that shows the feature is available but needs vision model
            return {
                "error": "当前Agnes AI API不支持视觉识别功能，请使用文本描述代替图片上传",
                "dishes": [],
                "message": "请描述您想识别的食物，例如：'一盘红烧肉配米饭'"
            }
        except Exception as e:
            return {"error": f"识别失败: {e}", "dishes": []}

    async def recommend_by_image(self, image_path: str, profile: dict) -> dict:
        """
        Use food image to recommend personalized meal plan.
        Combines image recognition with user profile context.
        """
        recognition_result = await self.recognize_food_image(image_path)
        if "error" in recognition_result:
            return recognition_result

        # Get recipes from database
        recipes = get_active_recipes()
        indexer = get_faiss()

        # Use recognized dish name to search FAISS
        recognized_dish = recognition_result.get("recognized_dish", "")
        if recognized_dish:
            faiss_results = indexer.search(recognized_dish, top_k=10)
            matched_recipes = []
            for score, idx, recipe in faiss_results:
                if recipe.get("id"):
                    matched_recipes.append(recipe)
            if matched_recipes:
                recipes = matched_recipes[:10]

        # Filter by user profile (allergens, chronic conditions)
        allergens = set(profile.get("allergens", []))
        chronic = profile.get("chronic", [])
        from .rag_recommender import RagRecommender
        blacklist_cfg = await get_blacklist_config()
        filtered = RagRecommender.filter_by_blacklist(
            recipes,
            allergens=allergens,
            chronic_conditions=chronic,
            global_allergens=blacklist_cfg.get("global_allergens", []),
        )

        return {
            "recognition": recognition_result,
            "matched_recipes": filtered[:8],
            "total_available": len(filtered),
        }

    async def generate_food_image(self, dish_name: str, style: str = "photorealistic") -> Optional[str]:
        """
        Generate food image from text description.
        Returns local path to generated image.
        """
        # Note: This would use Agnes Image API, but for now return None
        # as image generation requires separate API endpoint
        return None


_instance: Optional[MultimodalService] = None


def get_multimodal_service() -> MultimodalService:
    global _instance
    if _instance is None:
        _instance = MultimodalService()
    return _instance
