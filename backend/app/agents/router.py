"""Low-latency deterministic intent routing and task graphs."""
from __future__ import annotations

from dataclasses import dataclass

from .models import AgentName, Intent


@dataclass(frozen=True, slots=True)
class TaskGraph:
    parallel_first: tuple[AgentName, ...]
    sequential: tuple[AgentName, ...]


class IntentRouter:
    """基于关键词的考研意图路由（规则可复算，论文中可解释）。"""

    _KEYWORDS: tuple[tuple[Intent, tuple[str, ...]], ...] = (
        (
            Intent.STUDY_PLAN,
            ("复习计划", "学习计划", "备考计划", "计划表", "规划", "怎么安排", "基础阶段", "强化阶段", "冲刺阶段", "作息", "时间表"),
        ),
        (
            Intent.EXERCISE_QA,
            ("真题", "练习题", "习题", "刷题", "题目", "做题", "模拟题", "题型", "怎么解", "怎么做", "解析"),
        ),
        (
            Intent.KNOWLEDGE_QA,
            ("知识点", "考点", "概念", "定义", "公式", "定理", "原理", "法则", "是什么", "什么意思", "区别", "总结", "讲解", "答疑", "怎么理解", "词汇", "单词", "语法", "长难句", "高频", "背诵", "记忆方法"),
        ),
    )

    def classify(self, message: str) -> Intent:
        normalized = message.strip().lower()
        for intent, keywords in self._KEYWORDS:
            if any(keyword in normalized for keyword in keywords):
                return intent
        if any(keyword in normalized for keyword in ("我", "我的", "错题", "薄弱", "进度", "记得", "记住", "目标", "报考")):
            return Intent.PERSONALIZED_QA
        return Intent.GENERAL_QA

    def graph_for(self, intent: Intent) -> TaskGraph:
        graphs: dict[Intent, TaskGraph] = {
            # 通用问答也先检索知识库（RAG 本色）：有证据则溯源回答，无证据模型兜底
            Intent.GENERAL_QA: TaskGraph((AgentName.RETRIEVAL,), (AgentName.ANSWER,)),
            Intent.PERSONALIZED_QA: TaskGraph(
                (AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.ANSWER,)
            ),
            Intent.KNOWLEDGE_QA: TaskGraph(
                (AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.ANSWER,)
            ),
            Intent.EXERCISE_QA: TaskGraph(
                (AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.ANSWER,)
            ),
            Intent.STUDY_PLAN: TaskGraph(
                (AgentName.MEMORY,), (AgentName.PLANNER, AgentName.ANSWER)
            ),
        }
        return graphs[intent]
