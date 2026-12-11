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
            Intent.EXAM_POINT,
            ("考点梳理", "梳理考点", "考点清单", "知识点清单", "考纲", "复习重点", "重点知识", "知识框架", "考点总结", "有哪些考点", "重点复习", "知识体系", "高频考点", "核心考点", "考点分布", "复习要点"),
        ),
        (
            Intent.STUDY_PLAN,
            ("复习计划", "学习计划", "备考计划", "计划表", "规划", "怎么安排", "基础阶段", "强化阶段", "冲刺阶段", "作息", "时间表"),
        ),
        (
            Intent.EXERCISE_QA,
            ("真题", "练习题", "习题", "刷题", "题目", "做题", "模拟题", "题型", "怎么解", "怎么做", "解析", "计算题", "怎么算", "怎么计算"),
        ),
        (
            Intent.KNOWLEDGE_QA,
            ("知识点", "考点", "概念", "定义", "公式", "定理", "原理", "法则", "是什么", "什么意思", "区别", "总结", "讲解", "答疑", "怎么理解", "词汇", "单词", "语法", "长难句", "高频", "背诵", "记忆方法"),
        ),
    )

    # 考研领域信号词：query 命中其中任意一个即视为"在考研语境内"，否则会判为离题。
    # 覆盖科目 / 知识点 / 行为 / 备考情绪，尽量宽，避免把"最近很焦虑"这类备考状态误拒。
    _DOMAIN_SIGNALS: tuple[str, ...] = (
        # 科目
        "考研", "政治", "数学", "英语", "专业课", "408", "计算机", "公共课", "线代", "高数",
        # 内容 / 知识点
        "真题", "考点", "知识点", "概念", "定义", "公式", "定理", "原理", "复习", "背诵",
        "单词", "词汇", "语法", "阅读", "作文", "长难句", "极限", "导数", "积分", "行列式",
        "矩阵", "线性代数", "概率", "微分", "中值", "马克思主义", "毛概", "毛泽东", "时政", "计算",
        "组成原理", "操作系统", "数据结构", "计算机网络", "汇编", "信号", "控制",
        # 数学：只收多字术语，避免单字把离题问题也放进来
        "无穷小", "无穷大", "等价无穷", "连续", "间断", "渐近线", "泰勒", "麦克劳林", "洛必达",
        "拉格朗日", "罗尔", "柯西", "极值", "单调性", "凹凸性", "不定积分", "定积分", "重积分",
        "曲线积分", "级数", "收敛", "发散", "微分方程", "特征值", "逆矩阵", "向量组", "正交",
        "二次型", "随机变量", "期望", "方差", "正态分布", "大数定律", "假设检验", "不等式",
        "数列", "三角函数", "函数", "加减法", "反例",
        # 英语
        "完形", "新题型", "时态", "从句", "词根", "翻译", "听力", "英译汉", "阅读", "范文",
        # 政治
        "马原", "马哲", "史纲", "思修", "毛中特", "辩证法", "唯物", "唯心", "生产力",
        "生产关系", "价值规律", "矛盾论", "剩余价值",
        # 408 / 计算机专业课
        "进程", "线程", "死锁", "内存管理", "虚拟内存", "页表", "中断", "流水线", "指令",
        "排序", "查找", "哈希", "二叉树", "链表", "队列", "图论", "tcp", "http", "协议",
        "关系代数", "范式", "事务", "索引", "缓存",
        # 行为
        "刷题", "做题", "计划", "规划", "安排", "薄弱", "错题", "目标", "报考", "院校",
        "分数线", "上岸", "调剂", "录取", "笔记", "备考", "学硕", "专硕",
        # 备考状态 / 情绪（避免误伤）
        "焦虑", "压力", "坚持", "心态", "作息", "自律", "效率", "学不进去", "想放弃", "紧张",
    )

    # 学科术语：命中也视为知识型提问，走"查库 + 引用"而不是纯聊天。
    # 关键词表只能覆盖"知识点/怎么算"这类提问方式，覆盖不到"等价无穷小为什么不能替换"这种纯术语提问。
    _TECH_TERMS: tuple[str, ...] = (
        "无穷小", "无穷大", "泰勒", "麦克劳林", "洛必达", "拉格朗日", "罗尔", "极值",
        "单调性", "凹凸性", "不定积分", "定积分", "重积分", "曲线积分", "级数", "收敛",
        "发散", "微分方程", "特征值", "逆矩阵", "向量组", "正交", "二次型", "随机变量",
        "期望", "方差", "正态分布", "假设检验", "不等式", "数列", "三角函数", "反例",
        "完形", "长难句", "从句", "词根", "辩证法", "唯物", "唯心", "价值规律",
        "进程", "线程", "死锁", "页表", "流水线", "二叉树", "链表", "哈希", "关系代数", "范式",
    )

    def _has_domain_signal(self, normalized: str) -> bool:
        return any(sig in normalized for sig in self._DOMAIN_SIGNALS)

    def _has_tech_term(self, normalized: str) -> bool:
        return any(term in normalized for term in self._TECH_TERMS)

    def classify(self, message: str) -> Intent:
        normalized = message.strip().lower()
        # 组合语义优先于单关键词："梳理/整理 + 考点/知识点/考纲/要点" 指向考点梳理（如「帮我梳理下极限的考点」）
        if ("梳理" in normalized or "整理" in normalized) and any(
            keyword in normalized for keyword in ("考点", "知识点", "知识体系", "考纲", "要点")
        ):
            return Intent.EXAM_POINT
        for intent, keywords in self._KEYWORDS:
            if any(keyword in normalized for keyword in keywords):
                return intent
        # 领域信号判断提到个性化之前：query 里没有任何考研相关词 → 直接离题（"帮我写诗""讲天气"这类）
        # 否则带"我"的无关请求（如"帮我写一首诗"）会被误判为个性化问答并挂上知识库引用
        if not self._has_domain_signal(normalized):
            return Intent.OFF_TOPIC
        # 有领域信号且涉及个人备考行为 → 结合学习记忆的个性化问答（查库 + 记忆）
        if any(keyword in normalized for keyword in ("错题", "薄弱", "进度", "目标", "报考", "记得", "记住", "院校")):
            return Intent.PERSONALIZED_QA
        # 纯术语提问（"等价无穷小为什么不能替换"）：没有"知识点/怎么算"这类提问词，但明显是学科问题，
        # 按知识问答处理，走检索 + 引用；否则会被降级成"不查库"的通用闲聊。
        if self._has_tech_term(normalized):
            return Intent.KNOWLEDGE_QA
        # 有考研语境但偏泛备考建议/闲聊 → 通用问答（不查库、不出引用，纯模型给建议）
        return Intent.GENERAL_QA

    def graph_for(self, intent: Intent) -> TaskGraph:
        graphs: dict[Intent, TaskGraph] = {
            # 通用/泛备考问答：不查库，纯模型给建议（非知识性问题不应挂着知识库引用）
            Intent.GENERAL_QA: TaskGraph((), (AgentName.ANSWER,)),
            # 离题：空图，编排器直接走婉拒（不查库、不引用、不编造）
            Intent.OFF_TOPIC: TaskGraph((), ()),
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
            Intent.EXAM_POINT: TaskGraph(
                (AgentName.MEMORY, AgentName.RETRIEVAL), (AgentName.EXAM_POINT,)
            ),
        }
        return graphs[intent]
