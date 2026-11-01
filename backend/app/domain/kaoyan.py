"""考研学习助手领域数据模型（阶段 1：数据层）。

与膳食领域的 domain/models.py 平行，服务考研助手场景的
四类核心数据：题库（真题）、知识点、错题本、学习计划。
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DomainModel(BaseModel):
    """与膳食领域一致的严格基类：禁止未知字段、自动去空白、赋值时校验。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, validate_assignment=True)


class Question(DomainModel):
    """一道考研题目（历年真题或练习题）。"""

    question_id: str = Field(min_length=1)
    subject: str = Field(min_length=1, description="科目：政治/英语/数学/专业课")
    question_type: str = Field(default="单选题", description="题型：单选题/多选题/填空题/简答题/解答题等")
    stem: str = Field(min_length=1, description="题干")
    options: dict[str, str] = Field(
        default_factory=dict,
        description="选项，如 {\"A\": \"...\", \"B\": \"...\"}，客观题使用",
    )
    answer: str = Field(default="", description="参考答案（客观题为选项字母，主观题为要点文本）")
    analysis: str = Field(default="", description="答案解析")
    knowledge_points: list[str] = Field(default_factory=list, description="关联知识点标签")
    difficulty: int = Field(default=3, ge=1, le=5, description="难度 1-5")
    year: int | None = Field(default=None, ge=1990, le=2100, description="真题年份，练习题可为空")
    source: str = Field(default="", description="来源，如 2025年全国硕士研究生招生考试数学(一)")
    tags: list[str] = Field(default_factory=list)
    is_enabled: bool = True


class KnowledgePoint(DomainModel):
    """考研知识点（用于知识库检索与复习）。"""

    knowledge_point_id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    chapter: str = Field(default="", description="所属章节")
    name: str = Field(min_length=1, description="知识点名称")
    summary: str = Field(default="", description="一句话概要（用于检索摘要）")
    content: str = Field(default="", description="详细内容")
    keywords: list[str] = Field(default_factory=list, description="检索关键词")
    related_points: list[str] = Field(default_factory=list, description="关联知识点ID")


class WrongBookItem(DomainModel):
    """错题本条目（含复习节奏，可支撑艾宾浩斯复习提醒）。"""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    question_id: str = Field(min_length=1, description="题库题目ID，未入库的错题可为空字符串")
    question_text: str = Field(default="", description="题干文本（未关联题库时直接记录）")
    subject: str = Field(min_length=1)
    user_answer: str = Field(default="", description="用户作答内容")
    error_reason: str = Field(
        default="",
        description="错误原因归类：知识点薄弱/粗心/审题偏差/时间不足等",
    )
    knowledge_points: list[str] = Field(default_factory=list)
    status: str = Field(default="未掌握", description="掌握状态：未掌握/复习中/已掌握")
    review_count: int = Field(default=0, ge=0)
    next_review_at: datetime | None = Field(default=None, description="下次复习时间")
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)


class StudyPlan(DomainModel):
    """备考学习计划（按阶段与科目组织任务）。"""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    phase: str = Field(default="基础", description="备考阶段：基础/强化/冲刺")
    subject: str = Field(default="", description="科目，空表示全科")
    start_date: date | None = None
    end_date: date | None = None
    daily_hours: float = Field(default=6, ge=0, le=24, description="每日计划学习时长")
    tasks: list[dict[str, Any]] = Field(
        default_factory=list,
        description="任务项：[{date, subject, content, done}]",
    )
    progress: float = Field(default=0, ge=0, le=100, description="完成进度百分比")
    notes: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)
