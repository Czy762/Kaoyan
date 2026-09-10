"""Intent-aware asynchronous agent orchestration."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Sequence
from dataclasses import dataclass, field
from typing import Any

from ..memory.models import MemorySnapshot
from ..safety.models import RecipeCandidate
from ..safety.validator import RecipeAllowlist, SafetyEngine, SafetyValidationError
from .answer import AnswerAgent
from .models import (
    AgentContext,
    AgentName,
    AgentResult,
    DoctorResult,
    Evidence,
    Intent,
    NutritionResult,
    PlanResult,
    TurnResult,
    TurnStatus,
)
from .router import IntentRouter
from .specialists import DoctorAgent, MemoryAgent, NutritionAgent, PlannerAgent, RetrievalAgent


class AgentDependencyError(RuntimeError):
    pass


class StaleAgentResultError(RuntimeError):
    pass


@dataclass(slots=True)
class _PreparedTurn:
    context: AgentContext
    intent: Intent
    results: dict[AgentName, AgentResult[Any]] = field(default_factory=dict)
    memory: MemorySnapshot | None = None
    evidence: list[Evidence] = field(default_factory=list)
    nutrition: NutritionResult | None = None
    plan: PlanResult | None = None
    doctor: DoctorResult | None = None
    safe_recipes: list[RecipeCandidate] = field(default_factory=list)
    allowlist: RecipeAllowlist | None = None
    status: TurnStatus = TurnStatus.COMPLETED
    clarification: str | None = None
    warnings: list[str] = field(default_factory=list)


class AgentOrchestrator:
    """Runs only the nodes selected by the intent graph and guards turn isolation."""

    def __init__(
        self,
        *,
        answer: AnswerAgent,
        safety: SafetyEngine,
        memory: MemoryAgent | None = None,
        retrieval: RetrievalAgent | None = None,
        nutrition: NutritionAgent | None = None,
        planner: PlannerAgent | None = None,
        doctor: DoctorAgent | None = None,
        router: IntentRouter | None = None,
        node_timeout_seconds: float = 8.0,
    ) -> None:
        self._answer = answer
        self._safety = safety
        self._memory = memory
        self._retrieval = retrieval
        self._nutrition = nutrition
        self._planner = planner
        self._doctor = doctor
        self._router = router or IntentRouter()
        self._timeout = node_timeout_seconds

    async def run(self, context: AgentContext) -> TurnResult:
        prepared = await self._prepare(context)
        if prepared.status == TurnStatus.NEEDS_CONFIRMATION:
            return self._turn_result(prepared, prepared.clarification or "请先确认关键信息。")
        if prepared.status == TurnStatus.NO_SAFE_RESULT:
            return self._turn_result(prepared, "没有满足全部硬约束的可用菜谱，请仅调整非安全类偏好后重试。")

        answer_result = await self._run_answer(prepared)
        prepared.results[AgentName.ANSWER] = answer_result
        return self._turn_result(prepared, str(answer_result.payload))

    async def stream(self, context: AgentContext) -> AsyncIterator[str]:
        prepared = await self._prepare(context)
        if prepared.status == TurnStatus.NEEDS_CONFIRMATION:
            yield prepared.clarification or "请先确认关键信息。"
            return
        if prepared.status == TurnStatus.NO_SAFE_RESULT:
            yield "没有满足全部硬约束的可用菜谱，请仅调整非安全类偏好后重试。"
            return
        async for token in self._answer.stream(
            prepared.context,
            memory=prepared.memory,
            evidence=prepared.evidence,
            nutrition=prepared.nutrition,
            plan=prepared.plan,
            doctor=prepared.doctor,
            safe_recipes=prepared.safe_recipes,
            allowlist=prepared.allowlist,
        ):
            yield token

    async def _prepare(self, context: AgentContext) -> _PreparedTurn:
        intent = context.intent or self._router.classify(
            context.user_message,
            has_food_image_terms=bool(context.food_search_terms),
        )
        prepared = _PreparedTurn(context=context, intent=intent)
        graph = self._router.graph_for(intent)

        first_tasks: dict[AgentName, asyncio.Task[AgentResult[Any]]] = {}
        for name in graph.parallel_first:
            first_tasks[name] = asyncio.create_task(self._run_initial(name, context))
        if first_tasks:
            completed = await asyncio.gather(*first_tasks.values())
            for result in completed:
                self._accept_result(context, result)
                prepared.results[result.agent] = result

        memory_result = prepared.results.get(AgentName.MEMORY)
        if memory_result is not None:
            prepared.memory = MemorySnapshot.model_validate(memory_result.payload)
        retrieval_result = prepared.results.get(AgentName.RETRIEVAL)
        if retrieval_result is not None:
            prepared.evidence = [Evidence.model_validate(item) for item in retrieval_result.payload]

        recipe_intent = intent in {
            Intent.RECIPE_SEARCH,
            Intent.NUTRITION_ANALYSIS,
            Intent.MEAL_PLAN,
            Intent.FOOD_IMAGE_SEARCH,
        }
        if recipe_intent:
            candidates = self._canonical_candidates(context.candidate_recipes, prepared.evidence)
            constraints = self._safety.union_constraints(context.participant_constraints)
            validation = self._safety.pre_validate(
                candidates,
                constraints,
                require_nutrition=context.require_precise_nutrition,
            )
            prepared.warnings.extend(issue.message for issue in validation.issues)
            prepared.safe_recipes = validation.accepted
            if not prepared.safe_recipes:
                prepared.status = TurnStatus.NO_SAFE_RESULT
                return prepared
            prepared.allowlist = RecipeAllowlist(validation.allowed_recipe_ids)

        for name in graph.sequential:
            if name == AgentName.ANSWER:
                continue
            result = await self._run_sequential(name, prepared)
            self._accept_result(context, result)
            prepared.results[name] = result
            if name == AgentName.NUTRITION:
                prepared.nutrition = NutritionResult.model_validate(result.payload)
            elif name == AgentName.PLANNER:
                prepared.plan = PlanResult.model_validate(result.payload)
                if prepared.allowlist is None:
                    raise SafetyValidationError("规划 Agent 缺少候选菜谱白名单")
                constraints = self._safety.union_constraints(context.participant_constraints)
                post = self._safety.post_validate(
                    prepared.plan.recipe_ids,
                    prepared.allowlist,
                    prepared.safe_recipes,
                    constraints,
                    require_nutrition=context.require_precise_nutrition,
                )
                prepared.warnings.extend(issue.message for issue in post.issues)
                if not post.safe or not post.accepted:
                    prepared.status = TurnStatus.NO_SAFE_RESULT
                    return prepared
            elif name == AgentName.DOCTOR:
                prepared.doctor = DoctorResult.model_validate(result.payload)
                if prepared.doctor.needs_confirmation:
                    prepared.status = TurnStatus.NEEDS_CONFIRMATION
                    prepared.clarification = prepared.doctor.clarification
                    return prepared
        return prepared

    async def _run_initial(self, name: AgentName, context: AgentContext) -> AgentResult[Any]:
        if name == AgentName.MEMORY:
            return await self._timed(self._require(self._memory, name).run(context))
        if name == AgentName.RETRIEVAL:
            return await self._timed(self._require(self._retrieval, name).run(context))
        raise AgentDependencyError(f"节点 {name} 不能出现在并行首批")

    async def _run_sequential(self, name: AgentName, prepared: _PreparedTurn) -> AgentResult[Any]:
        if name == AgentName.NUTRITION:
            return await self._timed(
                self._require(self._nutrition, name).run(prepared.context, prepared.safe_recipes)
            )
        if name == AgentName.PLANNER:
            return await self._timed(
                self._require(self._planner, name).run(
                    prepared.context,
                    prepared.safe_recipes,
                    prepared.nutrition,
                )
            )
        if name == AgentName.DOCTOR:
            return await self._timed(
                self._require(self._doctor, name).run(prepared.context, prepared.evidence)
            )
        raise AgentDependencyError(f"未知顺序节点: {name}")

    async def _run_answer(self, prepared: _PreparedTurn) -> AgentResult[str]:
        result = await self._timed(
            self._answer.run(
                prepared.context,
                memory=prepared.memory,
                evidence=prepared.evidence,
                nutrition=prepared.nutrition,
                plan=prepared.plan,
                doctor=prepared.doctor,
                safe_recipes=prepared.safe_recipes,
                allowlist=prepared.allowlist,
            )
        )
        self._accept_result(prepared.context, result)
        return result

    async def _timed(self, awaitable: Awaitable[AgentResult[Any]]) -> AgentResult[Any]:
        return await asyncio.wait_for(awaitable, timeout=self._timeout)

    @staticmethod
    def _require(agent, name: AgentName):
        if agent is None:
            raise AgentDependencyError(f"意图所需 Agent 未注入: {name.value}")
        return agent

    @staticmethod
    def _accept_result(context: AgentContext, result: AgentResult[Any]) -> None:
        identity = (result.turn_id, result.profile_id, result.profile_version)
        expected = (context.turn_id, context.profile_id, context.profile_version)
        if identity != expected:
            raise StaleAgentResultError(
                f"Agent 结果与当前轮次不匹配: expected={expected!r}, actual={identity!r}"
            )

    @staticmethod
    def _canonical_candidates(
        supplied: Sequence[RecipeCandidate],
        evidence: Sequence[Evidence],
    ) -> list[RecipeCandidate]:
        by_id = {recipe.recipe_id: recipe for recipe in supplied}
        for item in evidence:
            if item.recipe is not None:
                by_id[item.recipe.recipe_id] = item.recipe
        return list(by_id.values())

    @staticmethod
    def _turn_result(prepared: _PreparedTurn, answer: str) -> TurnResult:
        recipe_ids = prepared.plan.recipe_ids if prepared.plan is not None else []
        return TurnResult(
            turn_id=prepared.context.turn_id,
            profile_id=prepared.context.profile_id,
            profile_version=prepared.context.profile_version,
            intent=prepared.intent,
            status=prepared.status,
            answer=answer,
            recipe_ids=recipe_ids,
            clarification=prepared.clarification,
            warnings=list(dict.fromkeys(prepared.warnings)),
            agent_results=prepared.results,
        )
