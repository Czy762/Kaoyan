"""Specialist nodes with narrow, typed responsibilities."""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any, Sequence

from ..memory.models import MemorySnapshot
from ..memory.ports import MemoryServicePort
from ..multimodal.client import MultimodalClient
from ..multimodal.models import ChatMessage
from .models import (
    AgentContext,
    AgentName,
    AgentResult,
    Evidence,
    ExamPointResult,
    StudyPlanResult,
)
from .ports import RetrievalPort, StudyPlannerPort

logger = logging.getLogger(__name__)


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
        payload = await self._retrieval.retrieve(
            query=context.user_message,
            limit=self._limit,
            document_id=context.knowledge_document_id or None,
            owner_id=context.owner_id or None,
        )
        return result_for(context, AgentName.RETRIEVAL, payload)


class StudyPlannerAgent:
    """生成结构化备考学习计划。"""

    def __init__(self, planner: StudyPlannerPort) -> None:
        self._planner = planner

    async def run(self, context: AgentContext) -> AgentResult[StudyPlanResult]:
        payload = await self._planner.plan(context=context)
        return result_for(context, AgentName.PLANNER, payload, payload.warnings)


class ExamPointAgent:
    """考点梳理：流式输出自然语言考点梳理，同时后台解析结构化考点与关联图谱数据。

    输出格式约定：模型先输出自然语言中文梳理（流式呈现），
    正文结束后独占一行输出 ```json 块（结构化考点，供前端渲染卡片与图谱）。
    后端在流式过程中剥离 JSON 块：只向前端转发自然语言文本。
    """

    _JSON_START = "```json"
    _JSON_END = "```"

    def __init__(self, client: MultimodalClient) -> None:
        self._client = client
        self.last_result: ExamPointResult | None = None
        self.warnings: list[str] = []

    def _build_messages(
        self, context: AgentContext, evidence: Sequence[Evidence], memory: MemorySnapshot | None
    ) -> list[ChatMessage]:
        recent = []
        if memory is not None:
            recent = [item.model_dump() for item in memory.recent]
        payload: dict[str, Any] = {
            "question": context.user_message,
            "study_profile": context.study_profile,
            "relevant_recent_changes": recent,
            "evidence": [item.model_dump() for item in evidence],
        }
        instruction = (
            "你是考研考点梳理专家。请基于上述检索证据与备考档案，围绕用户问题梳理该主题的核心考点。\n"
            "输出分两部分：\n"
            "第一部分（用户直接阅读）：自然语言的中文考点梳理，语气像学长学姐交流。"
            "用分点列出考点，每个考点注明重要程度（高频/中频/低频）并给一句话核心，最后给一句复习建议。"
            "不要在正文中提及『资料名』『页码』，也不要在正文中输出任何 JSON。\n"
            "第二部分（供系统渲染知识图谱）：全部自然语言结束后，单独换行输出一个 markdown 代码块，格式如下：\n"
            "```json\n"
            '{"subject":"科目","summary":"一段话总结考点分布与复习优先级","points":['
            '{"name":"考点名","chapter":"所属章节","importance":"高频|中频|低频",'
            '"related":["关联考点1","关联考点2"],"explain":"一句话讲清核心"}]}\n'
            "```\n"
            "要求：考点 6-10 个；importance 只取 高频/中频/低频；related 是与该考点有关联的其他考点名；"
            "explain 用一句话讲清该考点的核心内容；所有内容必须来自检索证据，不得编造；"
            "JSON 代码块必须是输出中唯一的代码块，且位于最末尾。"
        )
        return [
            ChatMessage(role="system", content=instruction),
            ChatMessage(role="user", content=json.dumps(payload, ensure_ascii=False, default=str)),
        ]

    async def stream(
        self,
        context: AgentContext,
        *,
        evidence: Sequence[Evidence] = (),
        memory: MemorySnapshot | None = None,
    ) -> AsyncIterator[str]:
        """流式输出自然语言部分；JSON 块被剥离，解析结果写入 last_result。"""
        self.last_result = None
        self.warnings = []
        messages = self._build_messages(context, evidence, memory)
        json_buf: list[str] = []
        in_json = False
        tail_buf = ""
        try:
            async for token in self._client.stream_text(messages, temperature=0.1):
                if in_json:
                    json_buf.append(token)
                    continue
                tail_buf += token
                idx = tail_buf.find(self._JSON_START)
                if idx != -1:
                    in_json = True
                    json_buf.append(tail_buf[idx + len(self._JSON_START):])
                    head = tail_buf[:idx]
                    if head:
                        yield head
                    tail_buf = ""
                else:
                    # 保留末尾少量字符以便检测跨 token 的 ```json 标记
                    keep = max(0, len(tail_buf) - 8)
                    if keep:
                        yield tail_buf[:keep]
                        tail_buf = tail_buf[keep:]
            if tail_buf:
                yield tail_buf
            raw_json = "".join(json_buf)
            end = raw_json.rfind(self._JSON_END)
            if end != -1:
                raw_json = raw_json[:end]
            raw_json = raw_json.strip()
            if raw_json:
                result = ExamPointResult.model_validate(_extract_json_object(raw_json))
                if not result.points:
                    self.warnings.append("考点梳理未生成有效考点")
                self.last_result = result
            else:
                self.warnings.append("考点梳理未返回结构化数据，图谱不可用")
        except Exception as exc:
            logger.warning("ExamPointAgent 流式解析失败: %s", exc)
            self.warnings.append("考点图谱解析失败，仅展示文字梳理")

    async def run(
        self,
        context: AgentContext,
        *,
        evidence: Sequence[Evidence] = (),
        memory: MemorySnapshot | None = None,
    ) -> AgentResult[ExamPointResult]:
        tokens = [token async for token in self.stream(context, evidence=evidence, memory=memory)]
        text = "".join(tokens)
        if self.last_result is None:
            result = ExamPointResult(subject="", summary=text or "暂时无法生成考点清单，请稍后重试或换一种问法。", points=[])
        else:
            result = self.last_result
        return result_for(context, AgentName.EXAM_POINT, result, list(self.warnings))


def _extract_json_object(text: str) -> dict[str, Any]:
    """从模型输出中提取 JSON 对象（容忍 markdown 代码块与前后杂讯）。"""
    import re

    text = re.sub(r"^```(?:json)?\s*", "", text.strip(), flags=re.MULTILINE)
    text = re.sub(r"\s*```\s*$", "", text.strip(), flags=re.MULTILINE)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("模型输出中未找到 JSON 对象")
    return json.loads(text[start : end + 1])
