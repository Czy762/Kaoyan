"""Persistence and confirmation ports for composition by routers."""
from __future__ import annotations

from typing import Protocol

from .models import CheckinMemoryProposal, PeriodPlan, PeriodPlanRequest, ReplanRequest, ReplanResult


class PeriodPlanBuilderPort(Protocol):
    async def build(self, request: PeriodPlanRequest) -> PeriodPlan: ...


class PeriodReplannerPort(Protocol):
    async def replan(self, request: ReplanRequest) -> ReplanResult: ...


class ConfirmedMemoryWriterPort(Protocol):
    async def write_confirmed(self, proposal: CheckinMemoryProposal) -> None: ...


class PeriodPlanRepositoryPort(Protocol):
    async def get_owned(self, plan_id: str, owner_id: str) -> PeriodPlan | None: ...

    async def save(self, plan: PeriodPlan) -> PeriodPlan: ...
