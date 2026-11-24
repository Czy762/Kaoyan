"""Injected asynchronous ports used by specialist agents."""
from __future__ import annotations

from typing import Protocol

from .models import AgentContext, Evidence, StudyPlanResult


class RetrievalPort(Protocol):
    """知识库检索端口：把用户问题映射为知识库证据列表。"""

    async def retrieve(
        self, *, query: str, limit: int, document_id: str | None = None,
        category: str | None = None, owner_id: str | None = None
    ) -> list[dict]: ...


class StudyPlannerPort(Protocol):
    """学习计划生成端口。"""

    async def plan(self, *, context: AgentContext) -> StudyPlanResult: ...
