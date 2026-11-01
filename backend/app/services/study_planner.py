"""考研学习计划生成器（规则驱动，可复算）。

作为多智能体编排中的 Planner 节点：根据用户消息中的科目、阶段、
时长等约束，生成结构化的「基础-强化-冲刺」备考计划。
不含大模型调用，结果可复现，便于论文描述与单元测试。
"""
from __future__ import annotations

import re
from typing import Any

from ..agents.models import AgentContext, StudyPlanResult

# 科目 -> 各阶段默认复习内容
_SUBJECT_CONTENT: dict[str, dict[str, list[str]]] = {
    "英语": {
        "基础": ["单词背诵（每天 50-80 个）", "长难句每日 5 句", "语法体系梳理"],
        "强化": ["真题阅读精读（每天 1-2 篇）", "完形填空与新题型专项", "翻译练习每周 2 篇"],
        "冲刺": ["近 10 年真题套卷限时模拟", "作文模板背诵与仿写", "错题与生词复盘"],
    },
    "数学": {
        "基础": ["教材/基础讲义通读", "课后习题逐题完成", "公式定理整理成册"],
        "强化": ["强化讲义与题型专项", "习题册刷题（660/1000 题等）", "错题整理与归类"],
        "冲刺": ["历年真题套卷限时模拟", "模拟卷查漏补缺", "公式手册每日回顾"],
    },
    "政治": {
        "基础": ["马原/毛中特框架梳理", "史纲时间线整理", "思修与法基要点阅读"],
        "强化": ["选择题专项训练", "高频考点背诵", "时政热点跟踪"],
        "冲刺": ["模拟卷限时练习", "分析题答题模板", "重点背诵与押题回顾"],
    },
    "专业课": {
        "基础": ["指定教材通读", "笔记与知识框架整理", "课后题练习"],
        "强化": ["历年真题逐题研究", "重点章节深度复习", "背诵类内容滚动记忆"],
        "冲刺": ["真题二刷与模拟", "高频考点集中背诵", "答题规范与时间训练"],
    },
}

_PHASES = ("基础", "强化", "冲刺")
_DEFAULT_MONTHS: dict[str, int] = {"基础": 2, "强化": 3, "冲刺": 1}
_DEFAULT_SUBJECTS = ("数学", "英语", "政治", "专业课")


def build_plan(
    *,
    subjects: tuple[str, ...],
    daily_hours: float,
    phase_months: dict[str, int],
) -> list[dict[str, Any]]:
    """按科目与阶段时长生成结构化任务列表（可复算，供路由与 Planner 共用）。"""
    plan: list[dict[str, Any]] = []
    for phase in _PHASES:
        months = phase_months.get(phase, _DEFAULT_MONTHS[phase])
        for subject in subjects:
            if subject not in _SUBJECT_CONTENT:
                continue
            for task in _SUBJECT_CONTENT[subject][phase]:
                plan.append({
                    "phase": phase,
                    "months": months,
                    "subject": subject,
                    "task": task,
                    "daily_hours": daily_hours,
                })
    return plan


class StudyPlanner:
    """规则驱动的备考计划生成器（StudyPlannerPort 实现）。"""

    async def plan(self, *, context: AgentContext) -> StudyPlanResult:
        message = (context.user_message or "").strip()

        # 1) 科目识别：显式提到的科目优先，否则默认四科
        mentioned = [subject for subject in _SUBJECT_CONTENT if subject in message]
        subjects = tuple(mentioned) if mentioned else _DEFAULT_SUBJECTS

        # 2) 每日时长：识别「每天/每日 X 小时」，默认 6 小时
        daily_hours = 6.0
        hour_match = re.search(r"每天|每日", message)
        hour_num = re.search(r"(\d+(?:\.\d+)?)\s*个?小时", message)
        if hour_num and (hour_match and hour_num.start() > hour_match.start()):
            daily_hours = float(hour_num.group(1))

        # 3) 各阶段时长：识别「基础/强化/冲刺 N 个月」，默认 2/3/1 个月
        phase_months: dict[str, int] = {}
        for phase in _PHASES:
            months = _DEFAULT_MONTHS[phase]
            m = re.search(rf"{phase}阶段?(\d+)\s*个?月", message)
            if m:
                months = int(m.group(1))
            phase_months[phase] = months

        # 4) 生成计划条目
        plan = build_plan(subjects=subjects, daily_hours=daily_hours, phase_months=phase_months)

        rationale = [
            f"按「基础-强化-冲刺」三阶段组织，默认时长 {phase_months['基础']}/{phase_months['强化']}/{phase_months['冲刺']} 个月，可随时调整。",
            f"覆盖科目：{'、'.join(subjects)}；每日建议学习 {daily_hours:g} 小时。",
            "建议每周日晚复盘本周完成度，并把错题加入错题本，按遗忘曲线安排复习。",
        ]
        warnings: list[str] = []
        if not mentioned:
            warnings.append("未识别到具体科目，按数学/英语/政治/专业课全科生成，可说明科目后重新生成。")

        return StudyPlanResult(plan=plan, rationale=rationale, warnings=warnings)
