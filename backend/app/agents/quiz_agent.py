"""QuizAgent：RAG 出题智能体。

基于知识库检索证据生成结构化练习题（单选题 / 判断题），
与对话编排层的其他专家智能体（RetrievalAgent / ExamPointAgent）共用同一套
RetrievalPort 与 MultimodalClient 端口。

设计要点（防幻觉三道闸）：
1. Prompt 约束：题目必须且只能来自检索证据，禁止使用模型自有知识编题；
2. 结构校验：答案必须落在选项键内、解析非空、题干去重，不合格题目直接丢弃；
3. 溯源标注：每题必须标注依据的证据（资料名 + 页码），校验不通过则降级为整体标注。

生成失败由调用方（routers/quiz.py）降级到内置题库 exercise_bank，
保证离线 / LLM 不可用时练习功能依然可用。
"""
from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ..multimodal.models import ChatMessage
from .ports import RetrievalPort

logger = logging.getLogger(__name__)

SUBJECTS = ("政治", "英语", "数学", "专业课")
QUESTION_TYPES = ("单选题", "判断题")

# 判断题选项固定，答案只允许 A（正确）/ B（错误）
_JUDGE_OPTIONS = {"A": "正确", "B": "错误"}


class QuizQuestion(BaseModel):
    """一道练习题（生成时的原始形态，含答案与解析）。"""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    question_type: str = Field(default="单选题")
    stem: str = Field(min_length=4, description="题干")
    options: dict[str, str] = Field(default_factory=dict, description="选项键值，如 {A:..., B:...}")
    answer: str = Field(min_length=1, description="正确选项键")
    analysis: str = Field(default="", description="解析")
    knowledge_points: list[str] = Field(default_factory=list)
    difficulty: int = Field(default=2, ge=1, le=3)
    source_title: str = Field(default="", description="出题依据的资料名")
    source_page: int = Field(default=0, ge=0, description="出题依据的页码")


class QuizGenerationOutput(BaseModel):
    """LLM 结构化输出的容器。"""

    model_config = ConfigDict(extra="ignore")

    questions: list[QuizQuestion] = Field(default_factory=list)


class QuizGenerationError(RuntimeError):
    """出题失败（检索无证据 / LLM 不可用 / 校验后题目不足）。"""


class QuizAgent:
    """RAG 出题智能体：证据检索 → 结构化出题 → 逐题校验。"""

    def __init__(self, client: Any, retrieval: RetrievalPort | None = None) -> None:
        self._client = client
        if retrieval is None:
            from ..retrieval.knowledge_adapter import KnowledgeRetrievalAdapter

            retrieval = KnowledgeRetrievalAdapter()
        self._retrieval = retrieval

    # ---------- Prompt ----------
    def _build_messages(
        self,
        *,
        subject: str,
        topic: str,
        difficulty: int,
        count: int,
        types: list[str],
        evidence: list[dict],
    ) -> list[ChatMessage]:
        type_rule = (
            "题目类型混合生成：单选题选项为 A/B/C/D 四项；"
            "判断题选项固定为 {\"A\":\"正确\",\"B\":\"错误\"}，答案只能是 A 或 B。"
            if len(types) > 1
            else "全部生成单选题，选项为 A/B/C/D 四项。"
            if types == ["single"]
            else "全部生成判断题，选项固定为 {\"A\":\"正确\",\"B\":\"错误\"}，答案只能是 A 或 B。"
        )
        math_rule = (
            "数学题目必须考概念辨析、性质判断或定义理解，禁止出需要复杂计算的题；"
            "选项之间的差异应当是概念性的。"
            if subject == "数学"
            else ""
        )
        evidence_block = "\n".join(
            f"[证据{i + 1}] 资料《{e.get('title', '')}》第{e.get('page', 0)}页：\n{e.get('snippet', '')[:600]}"
            for i, e in enumerate(evidence)
        )
        instruction = (
            "你是考研出题专家。请严格基于下面给出的知识库证据片段出题，"
            "禁止使用你自己的知识编造题目、数据或结论。\n"
            f"科目：{subject}；目标难度：{difficulty}（1=基础 2=中等 3=较难）；数量：{count} 道。\n"
            f"{type_rule}\n"
            f"{math_rule}\n"
            "每道题必须包含：question_type（单选题 或 判断题）、stem（题干）、"
            "options（选项字典）、answer（正确选项键）、analysis（解析，必须来自证据内容）、"
            "knowledge_points（考点列表）、difficulty（1-3）、"
            "source_title（出题依据的资料名，必须从证据中原样复制）、source_page（对应页码）。\n"
            "解析要讲清为什么选它、其他选项错在哪里；判断题解析要指出判断依据。\n"
            "题目之间不得重复，知识点分布要均匀覆盖证据。\n"
            "只输出一个 JSON 对象，格式："
            '{"questions":[{"question_type":"...","stem":"...","options":{...},'
            '"answer":"...","analysis":"...","knowledge_points":[...],"difficulty":2,'
            '"source_title":"...","source_page":0}]}，不要输出任何其他文字。\n\n'
            f"知识库证据：\n{evidence_block}"
        )
        topic_note = f"用户指定的考点方向：{topic}。" if topic else "考点方向由证据内容决定。"
        return [
            ChatMessage(role="system", content=instruction),
            ChatMessage(role="user", content=topic_note),
        ]

    # ---------- 校验 ----------
    def _validate_questions(
        self,
        raw_questions: list[dict],
        *,
        types: list[str],
        count: int,
        evidence_titles: set[str],
    ) -> tuple[list[QuizQuestion], list[str]]:
        warnings: list[str] = []
        seen_stems: set[str] = set()
        valid: list[QuizQuestion] = []

        for item in raw_questions[: count * 3]:
            try:
                q = QuizQuestion.model_validate(item)
            except Exception:
                continue
            if q.question_type not in QUESTION_TYPES:
                continue
            if types == ["single"] and q.question_type != "单选题":
                continue
            if types == ["judge"] and q.question_type != "判断题":
                continue
            if q.question_type == "判断题":
                q.options = dict(_JUDGE_OPTIONS)
                if q.answer not in ("A", "B"):
                    continue
            else:
                if not q.options or len(q.options) < 3 or q.answer not in q.options:
                    continue
            if not q.analysis:
                continue
            stem_key = q.stem[:40]
            if stem_key in seen_stems:
                continue
            seen_stems.add(stem_key)
            if q.source_title and evidence_titles and q.source_title not in evidence_titles:
                # 资料名被模型改写过：按前缀匹配纠正，纠正失败则清空（前端不显示溯源 chip）
                matched = next((t for t in evidence_titles if t and (t in q.source_title or q.source_title in t)), "")
                if matched:
                    q.source_title = matched
                else:
                    q.source_title = ""
                    q.source_page = 0
                    warnings.append("部分题目溯源资料名未匹配，已隐藏溯源标注")
            valid.append(q)
            if len(valid) >= count:
                break
        return valid, warnings

    # ---------- 主流程 ----------
    async def generate(
        self,
        *,
        subject: str,
        topic: str = "",
        difficulty: int = 2,
        count: int = 5,
        types: list[str] | None = None,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        if subject not in SUBJECTS:
            raise QuizGenerationError(f"subject must be one of {SUBJECTS}")
        types = types or ["single", "judge"]
        types = [t for t in types if t in ("single", "judge")] or ["single", "judge"]

        # 科目词参与检索（BM25 兜底路依赖词面命中），category 参数再硬过滤一次；
        # 泛词（"核心考点"之类）会让 Mongo $text 全文检索零命中，因此不放填充词
        query = " ".join(w for w in (subject, topic) if w).strip() or subject
        evidence = await self._retrieval.retrieve(
            query=query, limit=8, category=subject, owner_id=owner_id
        )
        evidence = [e for e in evidence if (e.get("snippet") or "").strip()]
        if not evidence:
            raise QuizGenerationError("知识库中没有检索到与该科目相关的资料，无法出题")

        evidence_titles = {e.get("title", "") for e in evidence if e.get("title")}
        messages = self._build_messages(
            subject=subject,
            topic=topic,
            difficulty=difficulty,
            count=count,
            types=types,
            evidence=evidence,
        )

        warnings: list[str] = []
        questions: list[QuizQuestion] = []
        # 两段式重试：第一次失败后把校验问题反馈给模型再试一次
        feedback = ""
        for attempt in (1, 2):
            msgs = list(messages)
            if feedback:
                msgs = msgs + [ChatMessage(role="user", content=feedback)]
            output = await self._client.structured(msgs, QuizGenerationOutput, temperature=0.3)
            questions, new_warnings = self._validate_questions(
                [q.model_dump() for q in output.questions],
                types=types,
                count=count,
                evidence_titles=evidence_titles,
            )
            warnings.extend(new_warnings)
            if len(questions) >= max(2, count // 2):
                break
            feedback = (
                f"上一轮生成的 {len(questions)} 道题未通过校验（要求：选项齐全、答案在选项内、"
                f"解析非空、题干不重复、类型为 {'/'.join(types)}）。请重新生成 {count} 道完全合格的题目。"
            )

        if not questions:
            raise QuizGenerationError("出题校验未通过（答案/选项/解析不完整），请稍后重试")
        if len(questions) < count:
            warnings.append(f"合格题目不足，本次仅返回 {len(questions)} 道")

        return {
            "subject": subject,
            "questions": [q.model_dump() for q in questions],
            "evidence": [
                {"title": e.get("title", ""), "page": int(e.get("page", 0) or 0), "snippet": (e.get("snippet") or "")[:200]}
                for e in evidence
            ],
            "warnings": warnings,
        }
