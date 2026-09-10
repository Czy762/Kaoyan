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
            "history": context.metadata.get("history", []),
        }
        parts: list[ContentPart] = [
            ContentPart(type="text", text=json.dumps(payload, ensure_ascii=False, default=str))
        ]
        # 附件图片直接交给多模态模型识别（如题目截图）
        for attachment in context.attachments:
            image_url = attachment.get("image_url")
            if image_url:
                parts.append(ContentPart(type="image_url", url=image_url))
        messages = [
            ChatMessage(
                role="system",
                content=(
                    "你是考研智能学习助手，负责知识点答疑、题目讲解与备考规划。"
                    "只能依据用户问题和给定 JSON 上下文回答；不得编造知识库中不存在的知识点、"
                    "题目答案或数据。引用资料时以《资料名》第X页标注来源。"
                    "若证据不足：先诚实说明当前知识库未覆盖该问题，再给出一般性学习建议，"
                    "或引导用户补充相应资料。"
                    "题目讲解顺序：先给解题思路，再给答案与易错点。"
                    "回答使用简洁的中文，必要时用分点或小标题组织。"
                ),
            ),
            ChatMessage(role="user", content=parts),
        ]
        async for token in self._client.stream_text(messages):
            yield token

    async def run(self, context: AgentContext, **kwargs) -> AgentResult[str]:
        tokens = [token async for token in self.stream(context, **kwargs)]
        return result_for(context, AgentName.ANSWER, "".join(tokens))
