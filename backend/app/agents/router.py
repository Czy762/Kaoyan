"""Low-latency deterministic intent routing and task graphs."""
from __future__ import annotations

from dataclasses import dataclass

from .models import AgentName, Intent


@dataclass(frozen=True, slots=True)
class TaskGraph:
    parallel_first: tuple[AgentName, ...]
    sequential: tuple[AgentName, ...]


class IntentRouter:
    _KEYWORDS: tuple[tuple[Intent, tuple[str, ...]], ...] = (
        (Intent.MEDICAL_DIET_ANALYSIS, ("体检", "指标", "化验", "血糖", "血脂", "尿酸", "胆固醇")),
        (Intent.MEAL_PLAN, ("计划", "菜单", "配餐", "一周", "三天", "30天", "多人餐", "宴席")),
        (Intent.NUTRITION_ANALYSIS, ("营养", "热量", "蛋白质", "脂肪", "碳水", "摄入")),
        (Intent.RECIPE_SEARCH, ("菜谱", "吃什么", "推荐菜", "换菜", "找菜")),
    )

    def classify(self, message: str, *, has_food_image_terms: bool = False) -> Intent:
        if has_food_image_terms:
            return Intent.FOOD_IMAGE_SEARCH
        normalized = message.strip().lower()
        for intent, keywords in self._KEYWORDS:
            if any(keyword in normalized for keyword in keywords):
                return intent
        if any(keyword in normalized for keyword in ("我", "我的", "最近", "忌口", "过敏")):
            return Intent.PERSONALIZED_QA
        return Intent.GENERAL_QA

    def graph_for(self, intent: Intent) -> TaskGraph:
        graphs = {
            Intent.GENERAL_QA: TaskGraph((), (AgentName.ANSWER,)),
            Intent.PERSONALIZED_QA: TaskGraph((AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.ANSWER,)),
            Intent.RECIPE_SEARCH: TaskGraph((AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.ANSWER,)),
            Intent.FOOD_IMAGE_SEARCH: TaskGraph((AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.ANSWER,)),
            Intent.NUTRITION_ANALYSIS: TaskGraph((AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.NUTRITION, AgentName.ANSWER)),
            Intent.MEAL_PLAN: TaskGraph(
                (AgentName.MEMORY, AgentName.RETRIEVAL),
                (AgentName.NUTRITION, AgentName.PLANNER, AgentName.ANSWER),
            ),
            Intent.MEDICAL_DIET_ANALYSIS: TaskGraph(
                (AgentName.MEMORY, AgentName.RETRIEVAL),
                (AgentName.DOCTOR, AgentName.ANSWER),
            ),
        }
        return graphs[intent]
