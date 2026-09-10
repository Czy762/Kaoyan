"""Specialist nodes with narrow, typed responsibilities."""
from __future__ import annotations

from collections.abc import Sequence

from ..memory.ports import MemoryServicePort
from ..multimodal.client import MultimodalClient
from ..multimodal.models import ChatMessage, DietaryMedicalAnalysis
from ..safety.models import RecipeCandidate
from .models import (
    AgentContext,
    AgentName,
    AgentResult,
    DoctorResult,
    Evidence,
    NutritionResult,
    PlanResult,
)
from .ports import NutritionPort, PlannerPort, RetrievalPort


def result_for(context: AgentContext, agent: AgentName, payload, warnings: list[str] | None = None):
    return AgentResult(
        agent=agent,
        turn_id=context.turn_id,
        profile_id=context.profile_id,
        profile_version=context.profile_version,
        payload=payload,
        warnings=warnings or [],
    )


class MemoryAgent:
    def __init__(self, service: MemoryServicePort) -> None:
        self._service = service

    async def run(self, context: AgentContext) -> AgentResult:
        snapshot = await self._service.snapshot(
            profile_id=context.profile_id,
            profile_version=context.profile_version,
            conversation_id=context.conversation_id,
            topic_keys=context.topic_keys,
        )
        return result_for(context, AgentName.MEMORY, snapshot)


class RetrievalAgent:
    def __init__(self, retrieval: RetrievalPort, *, limit: int = 60) -> None:
        self._retrieval = retrieval
        self._limit = limit

    async def run(self, context: AgentContext) -> AgentResult[list[Evidence]]:
        query = " ".join(context.food_search_terms) if context.food_search_terms else context.user_message
        evidence = await self._retrieval.retrieve(
            query=query,
            effective_profile=context.effective_profile,
            limit=self._limit,
        )
        return result_for(context, AgentName.RETRIEVAL, evidence)


class NutritionAgent:
    def __init__(self, nutrition: NutritionPort) -> None:
        self._nutrition = nutrition

    async def run(
        self,
        context: AgentContext,
        recipes: Sequence[RecipeCandidate],
    ) -> AgentResult[NutritionResult]:
        payload = await self._nutrition.analyze(
            effective_profile=context.effective_profile,
            recipes=recipes,
            participant_ids=[constraint.subject_id for constraint in context.participant_constraints],
            precise=context.require_precise_nutrition,
        )
        return result_for(context, AgentName.NUTRITION, payload, payload.warnings)


class PlannerAgent:
    def __init__(self, planner: PlannerPort) -> None:
        self._planner = planner

    async def run(
        self,
        context: AgentContext,
        recipes: Sequence[RecipeCandidate],
        nutrition: NutritionResult | None,
    ) -> AgentResult[PlanResult]:
        payload = await self._planner.plan(context=context, recipes=recipes, nutrition=nutrition)
        return result_for(context, AgentName.PLANNER, payload, payload.warnings)


class DoctorAgent:
    """Dietary analysis only; never diagnoses or discusses medication changes."""

    def __init__(self, client: MultimodalClient, *, confidence_threshold: float = 0.85) -> None:
        self._client = client
        self._threshold = confidence_threshold

    async def run(self, context: AgentContext, evidence: Sequence[Evidence]) -> AgentResult[DoctorResult]:
        ambiguous = [
            metric.metric
            for metric in context.medical_metrics
            if metric.confidence < self._threshold or metric.unit_ambiguous or not metric.unit
        ]
        if ambiguous:
            clarification = f"请先确认以下指标的数值或单位：{', '.join(dict.fromkeys(ambiguous))}"
            return result_for(
                context,
                AgentName.DOCTOR,
                DoctorResult(needs_confirmation=True, clarification=clarification),
            )

        analysis = await self._client.structured(
            [
                ChatMessage(
                    role="system",
                    content=(
                        "你是饮食分析助手，只讨论食物与饮食安排，不诊断疾病、不提供处方、"
                        "不建议开始、停止或调整任何药物。只使用提供的体检指标和证据；"
                        "不确定或高风险异常应建议就医确认。"
                    ),
                ),
                ChatMessage(
                    role="user",
                    content=(
                        f"用户问题：{context.user_message}\n"
                        f"体检指标：{[metric.model_dump() for metric in context.medical_metrics]}\n"
                        f"饮食证据：{[item.model_dump(exclude={'recipe'}) for item in evidence]}"
                    ),
                ),
            ],
            DietaryMedicalAnalysis,
        )
        return result_for(context, AgentName.DOCTOR, DoctorResult.model_validate(analysis.model_dump()))
