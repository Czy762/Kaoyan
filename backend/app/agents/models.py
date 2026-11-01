"""Pydantic 2 contracts shared by all agent nodes."""
from __future__ import annotations

from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field


class AgentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Intent(StrEnum):
    """考研助手意图集合。"""

    GENERAL_QA = "general_qa"            # 通用答疑
    KNOWLEDGE_QA = "knowledge_qa"        # 知识点查询 / 概念讲解
    EXERCISE_QA = "exercise_qa"          # 真题 / 练习题
    STUDY_PLAN = "study_plan"            # 生成备考学习计划
    PERSONALIZED_QA = "personalized_qa"  # 结合学习记忆的个性化问答
    EXAM_POINT = "exam_point"            # 考点梳理 / 知识点清单与关联图谱
    OFF_TOPIC = "off_topic"              # 与考研无关 / 领域外问题 → 学长式婉拒，不查库不出引用


class AgentName(StrEnum):
    MEMORY = "memory"
    RETRIEVAL = "retrieval"
    PLANNER = "planner"
    ANSWER = "answer"
    EXAM_POINT = "exam_point"


class TurnStatus(StrEnum):
    COMPLETED = "completed"
    NEEDS_CONFIRMATION = "needs_confirmation"
    NO_RESULT = "no_result"
    FAILED = "failed"


class Evidence(AgentModel):
    """一条知识库检索证据（对应 knowledge_documents 中的一个文档片段）。"""

    evidence_id: str = Field(min_length=1)
    title: str = Field(default="", description="资料名")
    snippet: str = Field(default="", description="命中的内容片段")
    source_ref: str = Field(default="", description="document_id")
    score: float = 0
    category: str = Field(default="", description="科目分类")
    page: int = Field(default=0, description="页码")


class StudyPlanResult(AgentModel):
    """规则化学习计划输出。"""

    plan: list[dict[str, Any]] = Field(default_factory=list)
    rationale: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ExamPoint(AgentModel):
    """一个结构化考点。"""

    name: str = Field(min_length=1, description="考点名称")
    chapter: str = Field(default="", description="所属章节")
    importance: str = Field(default="中频", description="重要程度：高频/中频/低频")
    related: list[str] = Field(default_factory=list, description="关联考点名称（用于构建知识图谱）")
    explain: str = Field(default="", description="一句话核心讲解")


class ExamPointResult(AgentModel):
    """考点梳理输出：结构化考点清单 + 关联图谱数据。"""

    subject: str = Field(default="", description="科目")
    summary: str = Field(default="", description="一段话总结该主题的考点分布")
    points: list[ExamPoint] = Field(default_factory=list)


class AgentContext(AgentModel):
    """一次对话轮次的上下文。"""

    turn_id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    profile_version: int = Field(ge=0)
    user_message: str = ""
    intent: Intent | None = None
    knowledge_document_id: str = Field(
        default="", description="知识库文档上下文：非空时本轮检索限定在该文档内"
    )
    topic_keys: list[str] = Field(default_factory=list)
    study_profile: dict[str, Any] = Field(default_factory=dict, description="备考档案（科目/阶段/目标等）")
    attachments: list[dict[str, Any]] = Field(
        default_factory=list,
        description="附件：[{id, kind, image_url, summary}]",
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


PayloadT = TypeVar("PayloadT")


class AgentResult(AgentModel, Generic[PayloadT]):
    agent: AgentName
    turn_id: str
    profile_id: str
    profile_version: int
    payload: PayloadT
    warnings: list[str] = Field(default_factory=list)


class TurnResult(AgentModel):
    turn_id: str
    profile_id: str
    profile_version: int
    intent: Intent
    status: TurnStatus
    answer: str
    clarification: str | None = None
    warnings: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    agent_results: dict[AgentName, AgentResult[Any]] = Field(default_factory=dict)
