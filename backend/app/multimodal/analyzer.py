"""Safe structured analysis for food and medical images."""
from __future__ import annotations

from .client import MultimodalClient
from .models import ChatMessage, ContentPart, FoodImageAnalysis, MedicalReportExtraction


class MultimodalAnalyzer:
    def __init__(self, client: MultimodalClient, *, metric_confidence_threshold: float = 0.85) -> None:
        self._client = client
        self._threshold = metric_confidence_threshold

    async def analyze_food_image(self, image_url: str, user_hint: str = "") -> FoodImageAnalysis:
        result = await self._client.structured(
            [
                ChatMessage(
                    role="system",
                    content=(
                        "识别图片中可见食物，仅输出用于检索正式菜谱库的中文搜索词和可见食材。"
                        "不得生成菜名、菜谱ID、营养值或推荐。存在歧义时必须要求用户确认。"
                    ),
                ),
                ChatMessage(
                    role="user",
                    content=[
                        ContentPart(type="text", text=user_hint or "请识别图片中的食物"),
                        ContentPart(type="image_url", url=image_url),
                    ],
                ),
            ],
            FoodImageAnalysis,
        )
        if result.confidence < self._threshold:
            return result.model_copy(
                update={"needs_confirmation": True, "clarification": result.clarification or "图片识别置信度较低，请确认食物或食材。"}
            )
        return result

    async def extract_medical_report(self, image_url: str) -> MedicalReportExtraction:
        result = await self._client.structured(
            [
                ChatMessage(
                    role="system",
                    content=(
                        "逐项提取体检指标，字段必须包含 metric/value/unit/reference/confidence。"
                        "不得诊断；看不清、单位歧义或多义字段必须标记待确认，不得猜测。"
                    ),
                ),
                ChatMessage(
                    role="user",
                    content=[
                        ContentPart(type="text", text="提取这份体检单的饮食分析所需指标"),
                        ContentPart(type="image_url", url=image_url),
                    ],
                ),
            ],
            MedicalReportExtraction,
        )
        unresolved = list(result.unresolved_fields)
        for metric in result.metrics:
            if metric.confidence < self._threshold or metric.unit_ambiguous or not metric.unit:
                unresolved.append(metric.metric)
        return result.model_copy(
            update={"unresolved_fields": list(dict.fromkeys(unresolved)), "needs_confirmation": bool(unresolved)}
        )
