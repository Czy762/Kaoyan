"""Specialist nodes with narrow, typed responsibilities."""
from __future__ import annotations

from ..memory.ports import MemoryServicePort
from .models import AgentContext, AgentName, AgentResult, StudyPlanResult
from .ports import RetrievalPort, StudyPlannerPort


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
    """加载学习记忆（进度、目标、薄弱点、偏好），供个性化回答使用。"""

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
    """从考研知识库检索与问题相关的证据片段。"""

    def __init__(self, retrieval: RetrievalPort, *, limit: int = 6) -> None:
        self._retrieval = retrieval
        self._limit = limit

    async def run(self, context: AgentContext) -> AgentResult[list[dict]]:
        payload = await self._retrieval.retrieve(query=context.user_message, limit=self._limit)
        return result_for(context, AgentName.RETRIEVAL, payload)


class StudyPlannerAgent:
    """生成结构化备考学习计划。"""

    def __init__(self, planner: StudyPlannerPort) -> None:
        self._planner = planner

    async def run(self, context: AgentContext) -> AgentResult[StudyPlanResult]:
        payload = await self._planner.plan(context=context)
        return result_for(context, AgentName.PLANNER, payload, payload.warnings)
