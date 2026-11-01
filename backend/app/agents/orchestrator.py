"""Intent-aware asynchronous agent orchestration."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable
from dataclasses import dataclass, field
from typing import Any

from ..memory.models import MemorySnapshot
from .answer import AnswerAgent
from .models import (
    AgentContext,
    AgentName,
    AgentResult,
    Evidence,
    ExamPointResult,
    Intent,
    StudyPlanResult,
    TurnResult,
    TurnStatus,
)
from .router import IntentRouter
from .specialists import ExamPointAgent, MemoryAgent, RetrievalAgent, StudyPlannerAgent


class AgentDependencyError(RuntimeError):
    pass


class StaleAgentResultError(RuntimeError):
    pass


logger = logging.getLogger(__name__)


@dataclass(slots=True)
class _PreparedTurn:
    context: AgentContext
    intent: Intent
    results: dict[AgentName, AgentResult[Any]] = field(default_factory=dict)
    memory: MemorySnapshot | None = None
    evidence: list[Evidence] = field(default_factory=list)
    plan: StudyPlanResult | None = None
    status: TurnStatus = TurnStatus.COMPLETED
    clarification: str | None = None
    warnings: list[str] = field(default_factory=list)


class AgentOrchestrator:
    """按意图图执行所选节点，并保证轮次隔离（防止跨轮串用结果）。"""

    # 离题/无关问题的学长式婉拒：优先由 LLM 流式生成针对性回复（就着用户那句无关的话反应），
    # 下面 2 条作为 LLM 未注入 / 调用失败时的兜底话术，保证离线也可用、不会挂。
    _OFF_TOPIC_REPLIES: tuple[str, ...] = (
        "同学，这个我不太在行哈——我这边是考研助手，主要帮你搞政治、英语、数学、专业课的知识点、真题和备考规划。你这个问题要是换个和考研相关的，比如哪科薄弱、真题怎么啃、时间怎么排，我都能陪你唠。要不咱先从你的备考情况说起？",
        "哈哈这个超出我的主场了。我擅长的是考研这块儿：给你讲知识点、拆解真题、梳理考点、排复习计划都行。你要是备考上有啥头疼的（哪科没底、时间不够、心态崩了），尽管问，我帮你想办法。",
    )
    _OFF_TOPIC_SYSTEM_PROMPT = (
        "你是考研智能学习助手里的一位学长，主要帮考研学生搞政治、英语、数学、专业课的知识点讲解、"
        "真题拆解、考点梳理和备考规划。用户现在问了一个和考研无关的问题。请自然、亲切地婉拒：\n"
        "1. 先就着他问的这个话题轻快回应一句（不敷衍、不指责），点明这不是你擅长/负责的领域；\n"
        "2. 简短说明你的主场是考研，能帮他做什么；\n"
        "3. 顺势把他引回考研备考（可以反问一句他的备考情况），语气像学长聊天，口语化。\n"
        "不要编造、不要给出该无关问题的实质答案、不要提知识库或引用、不要出现免责声明式的生硬套话。"
        "全程 60~100 字左右，只输出一段自然的话。"
    )
    _off_topic_counter = 0

    def __init__(
        self,
        *,
        answer: AnswerAgent,
        memory: MemoryAgent | None = None,
        retrieval: RetrievalAgent | None = None,
        planner: StudyPlannerAgent | None = None,
        exam_point: ExamPointAgent | None = None,
        router: IntentRouter | None = None,
        node_timeout_seconds: float = 15.0,
        off_topic_client: Any | None = None,
    ) -> None:
        self._answer = answer
        self._memory = memory
        self._retrieval = retrieval
        self._planner = planner
        self._exam_point = exam_point
        self._router = router or IntentRouter()
        self._timeout = node_timeout_seconds
        self._off_topic_client = off_topic_client
        # 最近一轮的检索证据 / 告警 / 意图（供上层组装引用与指标），与检索器 last_diagnostics 同模式
        self.last_evidence: list[Evidence] = []
        self.last_warnings: list[str] = []
        self.last_intent: Intent | None = None
        self.last_exam_point: ExamPointResult | None = None

    @classmethod
    def _next_off_topic_reply(cls) -> str:
        idx = cls._off_topic_counter % len(cls._OFF_TOPIC_REPLIES)
        cls._off_topic_counter += 1
        return cls._OFF_TOPIC_REPLIES[idx]

    async def _stream_off_topic_reply(self, context: AgentContext) -> AsyncIterator[str]:
        """离题问题：优先用 LLM 流式生成针对性学长式婉拒（就着用户那句无关的话反应，不像固定两句那么死板）；
        LLM 未注入 / 调用失败 / 空响应时，回落到硬编码兜底话术，保证任何情况下对话都不挂。"""
        client = self._off_topic_client
        if client is None:
            for ch in self._next_off_topic_reply():
                yield ch
            return
        try:
            from ..multimodal.models import ChatMessage

            messages = [
                ChatMessage(role="system", content=self._OFF_TOPIC_SYSTEM_PROMPT),
                ChatMessage(role="user", content=context.user_message or "（该提问与考研无关）"),
            ]
            buf: list[str] = []
            async for token in client.stream_text(messages, temperature=0.7):
                buf.append(token)
            text = "".join(buf).strip()
            if not text:
                text = self._next_off_topic_reply()
            # 逐字符 yield：走 SSE token 事件，前端打字机光标照常工作
            for ch in text:
                yield ch
        except Exception as exc:
            logger.warning("离题婉拒 LLM 生成失败，回落兜底话术: %s", exc)
            for ch in self._next_off_topic_reply():
                yield ch

    async def run(self, context: AgentContext) -> TurnResult:
        prepared = await self._prepare(context)
        if prepared.intent == Intent.OFF_TOPIC:
            self.last_evidence = []
            self.last_intent = Intent.OFF_TOPIC
            reply = "".join([tok async for tok in self._stream_off_topic_reply(context)])
            return self._turn_result(prepared, reply)
        if prepared.status == TurnStatus.NEEDS_CONFIRMATION:
            return self._turn_result(prepared, prepared.clarification or "请先补充必要信息。")
        if prepared.status == TurnStatus.NO_RESULT:
            return self._turn_result(prepared, "当前没有检索到相关知识，请稍后再试或补充资料。")
        if prepared.intent == Intent.EXAM_POINT:
            agent = self._require(self._exam_point, AgentName.EXAM_POINT)
            result = await agent.run(
                prepared.context,
                evidence=prepared.evidence,
                memory=prepared.memory,
            )
            self._accept_result(prepared.context, result)
            prepared.results[AgentName.EXAM_POINT] = result
            self.last_exam_point = ExamPointResult.model_validate(result.payload)
            return self._turn_result(prepared, "已生成考点清单与关联图谱。")
        answer_result = await self._run_answer(prepared)
        prepared.results[AgentName.ANSWER] = answer_result
        return self._turn_result(prepared, str(answer_result.payload))

    async def stream(self, context: AgentContext) -> AsyncIterator[str]:
        prepared = await self._prepare(context)
        self.last_evidence = prepared.evidence
        self.last_warnings = list(dict.fromkeys(prepared.warnings))
        self.last_intent = prepared.intent
        if prepared.intent == Intent.OFF_TOPIC:
            # 离题：不查库、不出引用。用 LLM 流式生成针对性学长式婉拒（失败自动回落硬编码兜底）
            async for token in self._stream_off_topic_reply(context):
                yield token
            return
        if prepared.status == TurnStatus.NEEDS_CONFIRMATION:
            yield prepared.clarification or "请先补充必要信息。"
            return
        if prepared.status == TurnStatus.NO_RESULT:
            yield "当前没有检索到相关知识，请稍后再试或补充资料。"
            return
        if prepared.intent == Intent.EXAM_POINT:
            # 考点梳理：流式输出自然语言梳理；结构化结果解析后写入 last_exam_point
            agent = self._require(self._exam_point, AgentName.EXAM_POINT)
            async for token in agent.stream(
                prepared.context,
                evidence=prepared.evidence,
                memory=prepared.memory,
            ):
                yield token
            if agent.last_result is not None:
                self.last_exam_point = agent.last_result
            if agent.warnings:
                self.last_warnings = list(dict.fromkeys([*self.last_warnings, *agent.warnings]))
            if self.last_exam_point is None:
                yield "暂时无法生成考点清单，请稍后重试。"
            return
        async for token in self._answer.stream(
            prepared.context,
            memory=prepared.memory,
            evidence=prepared.evidence,
            plan=prepared.plan,
        ):
            yield token

    async def _prepare(self, context: AgentContext) -> _PreparedTurn:
        intent = context.intent or self._router.classify(context.user_message)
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

        for name in graph.sequential:
            # ANSWER / EXAM_POINT 在 stream/run 阶段单独处理（避免与流式重复调用模型）
            if name in (AgentName.ANSWER, AgentName.EXAM_POINT):
                continue
            result = await self._run_sequential(name, prepared)
            self._accept_result(context, result)
            prepared.results[name] = result
            if name == AgentName.PLANNER:
                prepared.plan = StudyPlanResult.model_validate(result.payload)
        return prepared
    async def _run_initial(self, name: AgentName, context: AgentContext) -> AgentResult[Any]:
        if name == AgentName.MEMORY:
            return await self._timed(self._require(self._memory, name).run(context))
        if name == AgentName.RETRIEVAL:
            return await self._timed(self._require(self._retrieval, name).run(context))
        raise AgentDependencyError(f"节点 {name} 不能出现在并行首批")

    async def _run_sequential(self, name: AgentName, prepared: _PreparedTurn) -> AgentResult[Any]:
        if name == AgentName.PLANNER:
            return await self._timed(
                self._require(self._planner, name).run(prepared.context)
            )
        if name == AgentName.EXAM_POINT:
            return await self._timed(
                self._require(self._exam_point, name).run(
                    prepared.context,
                    evidence=prepared.evidence,
                    memory=prepared.memory,
                ),
                timeout=60.0,  # 考点梳理需生成结构化清单，放宽超时
            )
        raise AgentDependencyError(f"未知顺序节点: {name}")

    async def _run_answer(self, prepared: _PreparedTurn) -> AgentResult[str]:
        result = await self._timed(
            self._answer.run(
                prepared.context,
                memory=prepared.memory,
                evidence=prepared.evidence,
                plan=prepared.plan,
            )
        )
        self._accept_result(prepared.context, result)
        return result

    async def _timed(
        self, awaitable: Awaitable[AgentResult[Any]], timeout: float | None = None
    ) -> AgentResult[Any]:
        return await asyncio.wait_for(awaitable, timeout=timeout or self._timeout)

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
    def _turn_result(prepared: _PreparedTurn, answer: str) -> TurnResult:
        return TurnResult(
            turn_id=prepared.context.turn_id,
            profile_id=prepared.context.profile_id,
            profile_version=prepared.context.profile_version,
            intent=prepared.intent,
            status=prepared.status,
            answer=answer,
            clarification=prepared.clarification,
            warnings=list(dict.fromkeys(prepared.warnings)),
            evidence=prepared.evidence,
            agent_results=prepared.results,
        )
