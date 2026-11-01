"""Final language generation constrained to validated turn inputs."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

from ..memory.models import MemorySnapshot
from ..multimodal.client import MultimodalClient
from ..multimodal.models import ChatMessage, ContentPart
from .models import AgentContext, AgentName, AgentResult, Evidence, StudyPlanResult
from .specialists import result_for


class AnswerAgent:
    """考研回答生成：仅依据检索证据、学习记忆与计划输出回答，保证可溯源。"""

    def __init__(self, client: MultimodalClient) -> None:
        self._client = client

    async def stream(
        self,
        context: AgentContext,
        *,
        memory: MemorySnapshot | None,
        evidence: Sequence[Evidence],
        plan: StudyPlanResult | None,
    ) -> AsyncIterator[str]:
        recent_changes = []
        if memory is not None:
            recent_changes = [item.model_dump() for item in memory.recent]
        payload: Mapping[str, Any] = {
            "question": context.user_message,
            "study_profile": context.study_profile,
            "relevant_recent_changes": recent_changes,
            "evidence": [item.model_dump() for item in evidence],
            "study_plan": plan.model_dump() if plan else None,
        }
        parts: list[ContentPart] = [
            ContentPart(type="text", text=json.dumps(payload, ensure_ascii=False, default=str))
        ]
        # 附件图片直接交给多模态模型识别（如题目截图）
        for attachment in context.attachments:
            image_url = attachment.get("image_url")
            if image_url:
                parts.append(ContentPart(type="image_url", url=image_url))
        # 历史对话以标准多轮消息序列注入，保证一轮对话内的上下文记忆
        history_messages: list[ChatMessage] = []
        for item in context.metadata.get("history", []):
            role = item.get("role")
            content = item.get("content")
            if role in {"user", "assistant"} and content:
                history_messages.append(ChatMessage(role=role, content=str(content)))
        messages = [
            ChatMessage(
                role="system",
                content=(
                    "你是考研智能学习助手，帮考研学生答疑、讲题、做备考规划，语气像学长学姐交流，自然亲切。"
                    "回答依据给定的检索证据和学习记忆；正文里不要出现《资料名》或页码之类的标注。"
                    "回答末尾必须单独占一行输出【来源】：只列出你在回答中实际引用到的资料名（用到了才列，未用到的一律不要列），"
                    "多个资料名用顿号分隔；如果完全没有引用任何资料，就输出【来源】无。"
                    "没有依据的内容不编造。若证据不足：自然地说资料库暂未覆盖这类问题，"
                    "别生硬重复免责声明，随即给出通用学习建议或反问一句引导方向，"
                    "把话题引到能帮上忙的地方。"
                    "题目讲解顺序：先给解题思路，再给答案与易错点。"
                    "回答简洁、口语化的中文，必要时用分点或小标题。"
                    "对话历史中用户之前提到的个人信息、目标院校、薄弱科目等，后续回答应自然沿用，不要重复询问。"
                ),
            ),
            *history_messages,
            ChatMessage(role="user", content=parts),
        ]
        async for token in self._client.stream_text(messages):
            yield token

    async def run(self, context: AgentContext, **kwargs) -> AgentResult[str]:
        tokens = [token async for token in self.stream(context, **kwargs)]
        return result_for(context, AgentName.ANSWER, "".join(tokens))
