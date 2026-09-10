"""RAG-based dietary recommendation engine with hard blacklist filtering and knowledge grounding."""
from __future__ import annotations
import json
import asyncio
import re
from typing import AsyncGenerator, Optional
from openai import AsyncOpenAI
from ..core.config import settings
from .recipe_db import get_active_recipes, get_blacklist_config
from .faiss_indexer import get_faiss


class RagRecommender:
    """Core recommendation engine: FAISS retrieval → hard blacklist → LLM ranking."""

    def __init__(self) -> None:
        self._client: Optional[AsyncOpenAI] = None
        self._lock = asyncio.Lock()

    async def _get_client(self) -> Optional[AsyncOpenAI]:
        if self._client is not None:
            return self._client
        async with self._lock:
            if self._client is None and settings.OPENAI_API_KEY:
                try:
                    self._client = AsyncOpenAI(
                        api_key=settings.OPENAI_API_KEY,
                        base_url=settings.LLM_API_BASE,
                    )
                except Exception:
                    self._client = None
            return self._client

    @staticmethod
    async def filter_by_blacklist(
        recipes: list[dict],
        allergens: set[str],
        chronic_conditions: list[str],
        global_allergens: list[str],
    ) -> list[dict]:
        """Code-level hard filter — never rely on LLM for this."""
        blocked = set()
        blocked.update(a.lower() for a in allergens)
        blocked.update(a.lower() for a in global_allergens)

        chronic_blocked = set()
        blacklist_cfg = await get_blacklist_config()
        for cond in chronic_conditions:
            for item in blacklist_cfg.get("chronic_restrictions", {}).get(cond, []):
                chronic_blocked.add(item.lower())
        blocked.update(chronic_blocked)

        result = []
        for r in recipes:
            if any(
                any(b in ing.lower() for b in blocked)
                for ing in r.get("ingredients", [])
            ):
                continue
            if any(
                a.lower() in blocked
                for a in r.get("allergens", [])
            ):
                continue
            forbidden = r.get("forbidden_conditions", [])
            if any(fc in chronic_conditions for fc in forbidden):
                continue
            result.append(r)
        return result

    @staticmethod
    def detect_conflicts(profile: dict, meal_type: str, preferences: dict) -> list[str]:
        """Detect contradictory requirements before generation."""
        conflicts = []
        chronic = [str(c) for c in profile.get("chronic", [])]

        if "low_fat" in str(preferences.get("diet", "")).lower() or "低脂" in str(preferences.get("diet", "")):
            if "fried" in str(preferences.get("cooking_methods", "")).lower() or "油炸" in str(preferences.get("cooking_methods", "")):
                conflicts.append("低脂饮食与油炸烹饪方式冲突，请调整偏好")

        if "diabetes" in chronic or "糖尿病" in chronic:
            if preferences.get("include_dessert"):
                conflicts.append("糖尿病患者不建议含糖甜品，请移除甜点需求")

        if "gout" in chronic or "痛风" in chronic:
            likes = str(preferences.get("likes", ""))
            if any(item in likes for item in ["内脏", "啤酒", "海鲜"]):
                conflicts.append("痛风患者应避免高嘌呤食物（内脏、啤酒、部分海鲜），请调整偏好")

        if ("hypertension" in chronic or "高血压" in chronic) and preferences.get("salt") == "high":
            conflicts.append("高血压患者应避免高盐饮食，请将咸度偏好调整为清淡")

        return conflicts

    async def recommend_single(self, profile: dict, top_k: int = 8) -> dict:
        """Generate a single meal plan for one user profile."""
        allergens = set(profile.get("allergens", []))
        chronic = profile.get("chronic", [])
        preferences = profile.get("preferences", {})
        target_cal = profile.get("nutrition_goals", {}).get("target_calories") or profile.get("nutrition_goals", {}).get("daily_calories")
        meal_type = profile.get("meal_type", "lunch")

        conflicts = self.detect_conflicts(profile, meal_type, preferences)
        if conflicts:
            return {
                "conflicts": conflicts,
                "dishes": [],
                "notes": "需求存在矛盾，请先调整偏好",
                "blacklist_applied": list(allergens),
            }

        indexer = get_faiss()
        query_text = self._build_query(profile, meal_type)
        faiss_results = indexer.search(query_text, top_k=settings.FAISS_TOP_K)

        all_recipes = get_active_recipes()
        candidates = []
        for score, idx, recipe in faiss_results:
            if recipe.get("id"):
                candidates.append(recipe)
        if len(candidates) < 6:
            seen_ids = {c["id"] for c in candidates}
            for r in all_recipes:
                if r["id"] not in seen_ids:
                    candidates.append(r)

        blacklist_cfg = await get_blacklist_config()
        filtered = await self.filter_by_blacklist(
            candidates,
            allergens=allergens,
            chronic_conditions=chronic,
            global_allergens=blacklist_cfg.get("global_allergens", []),
        )

        if not filtered:
            return {"error": "过滤后无可用菜品", "dishes": [], "blacklist_applied": list(allergens)}

        selected = await self._llm_select(filtered, profile, target_cal or 600, top_k)
        total_nutr = self._compute_total(selected)

        return {
            "dishes": selected,
            "blacklist_applied": list(allergens),
            "total_nutrition": total_nutr,
            "notes": f"从{len(candidates)}道候选菜品中，已排除{len(candidates)-len(filtered)}道含过敏原/禁忌菜品",
        }

    async def recommend_multi(self, profiles: list[dict], num_dishes: int = 8, ratio_cold: float = 0.3, ratio_meat: float = 0.6) -> dict:
        """Multi-person banquet: unified blacklist, per-person nutrition."""
        merged_allergens = set()
        merged_chronic = []
        for p in profiles:
            merged_allergens.update(p.get("allergens", []))
            for c in p.get("chronic", []):
                if c not in merged_chronic:
                    merged_chronic.append(c)

        indexer = get_faiss()
        query = self._build_multi_query(profiles)
        faiss_results = indexer.search(query, top_k=settings.FAISS_TOP_K * 2)

        all_recipes = get_active_recipes()
        candidates = []
        seen = set()
        for _, _, r in faiss_results:
            rid = r.get("id")
            if rid and rid not in seen:
                candidates.append(r)
                seen.add(rid)
        if len(candidates) < num_dishes * 2:
            for r in all_recipes:
                if r["id"] not in seen:
                    candidates.append(r)
                    seen.add(r["id"])

        blacklist_cfg = await get_blacklist_config()
        filtered = await self.filter_by_blacklist(
            candidates,
            allergens=merged_allergens,
            chronic_conditions=merged_chronic,
            global_allergens=blacklist_cfg.get("global_allergens", []),
        )

        if not filtered:
            return {"error": "合并禁忌后无可用菜品", "dishes": [], "blacklist_applied": sorted(merged_allergens)}

        cold = [r for r in filtered if r.get("category") == "cold"]
        warm_meat = [r for r in filtered if r.get("category") == "warm_meat"]
        veg = [r for r in filtered if r.get("category") == "veg"]
        soup = [r for r in filtered if r.get("category") == "soup"]
        staple = [r for r in filtered if r.get("category") == "staple"]
        other = [r for r in filtered if r.get("category") not in ("cold", "warm_meat", "veg", "soup", "staple")]

        n_cold = max(1, round(num_dishes * ratio_cold))
        n_warm = num_dishes - n_cold
        n_meat = max(1, round(n_warm * ratio_meat))
        n_veg = max(1, n_warm - n_meat)

        selected: list[dict] = (
            cold[:n_cold]
            + warm_meat[:n_meat]
            + veg[:n_veg]
            + soup[:2]
            + staple[:1]
            + other[:max(0, num_dishes - len(cold[:n_cold]) - len(warm_meat[:n_meat]) - len(veg[:n_veg]) - 3)]
        )

        if len(selected) > num_dishes:
            selected = selected[:num_dishes]
        while len(selected) < num_dishes and other:
            dish = other.pop(0)
            if dish not in selected:
                selected.append(dish)

        per_person = [self._per_person_nutrition(selected, len(profiles)) for _ in profiles]
        total = self._compute_total(selected)
        dishes_out = [{"recipe_id": d["id"], "name": d["name"], "category": d.get("category", "other"), "ingredients": d.get("ingredients", []), "nutrition": d.get("nutrition", {})} for d in selected]

        return {
            "dishes": dishes_out,
            "total_nutrition": total,
            "per_person_nutrition": per_person,
            "blacklist_applied": sorted(merged_allergens),
            "notes": f"全员已排除{len(filtered) - len(selected)}道菜; 合并过敏原黑名单: {sorted(merged_allergens)}",
        }

    async def stream_dialog_response(self, utterance: str, session_state: dict, current_menu: Optional[list[dict]] = None) -> AsyncGenerator[str, None]:
        """Stream a dialog response token by token with knowledge grounding."""
        client = await self._get_client()
        if not client:
            yield self._fallback_response(utterance, session_state, current_menu)
            return

        # 1. 检索相关知识（无论是否选择档案，都检索PDF知识库）
        knowledge_ctx = ""
        citations = []  # 收集溯源信息
        try:
            from .knowledge_service import get_knowledge_service
            service = get_knowledge_service()
            profile = session_state.get("effective_profile", {})
            chronic = profile.get("chronic", []) if profile else []
            # 仅在有档案时才推断分类
            category = None
            if chronic:
                for c in chronic:
                    if "糖尿病" in c or "血糖" in c:
                        category = "糖尿病"
                        break
                    elif "高血压" in c or "血压" in c:
                        category = "高血压"
                        break
                    elif "痛风" in c or "尿酸" in c:
                        category = "痛风"
                        break
                    elif "肥胖" in c or "体重" in c:
                        category = "肥胖"
                        break
            results = await service.search(query=utterance, top_k=3, category=category)
            if results:
                knowledge_ctx = "\n\n## 相关健康知识：\n"
                for r in results:
                    guide = r.get("guide_name", "")
                    content = r.get("content", "")[:300]
                    doc_id = r.get("document_id", "")
                    page = r.get("page", 0)
                    knowledge_ctx += f"\n- 【{guide}】{content}...\n"
                    # 收集溯源信息，用于后续标注
                    if doc_id:
                        citations.append({
                            "document_id": doc_id,
                            "guide_name": guide,
                            "page": page,
                        })
        except Exception:
            pass

        # 2. 构建带溯源要求的 system prompt
        system = f"""你是专业营养师助手，服务于ZX-2026-0301个性化膳食规划系统。

【严格约束】
1. **禁止幻觉**：所有回答必须基于提供的知识库内容，不得编造不存在的膳食知识
2. **菜谱溯源**：推荐菜谱时必须标注来源文件，格式：[来源: 文件名.pdf]
3. **知识库优先**：当知识库有明确依据时，必须引用知识库内容
4. **不确定即说明**：无法从知识库找到依据时，明确告知用户"暂无相关知识"
5. **溯源标注**：所有引用必须包含文档ID和页码，格式：[来源: 文件名.pdf 第X页]

【当前健康知识参考】
{knowledge_ctx if knowledge_ctx else "（暂无相关知识片段）"}

【回答格式】
1. 先给出简洁结论
2. 说明依据来源（必须包含文档ID和页码）
3. 涉及慢病饮食时，必须标注指南来源
4. 语气专业、温暖、易懂

【重要】
- 当用户未选择健康档案时，仅基于知识库内容回答，不推断用户个人情况
- 当用户已选择档案时，结合档案信息与知识库内容回答
- 溯源标注格式必须为：[来源: 文件名.pdf 第X页]
- 如果无法从知识库找到依据，必须明确告知用户"""

        history = session_state.get("history", [])
        history_str = json.dumps(history[-6:], ensure_ascii=False)
        menu_ctx = ""
        if current_menu:
            menu_ctx = "\n当前菜单：" + json.dumps([{"name": d.get("name"), "recipe_id": d.get("recipe_id")} for d in current_menu], ensure_ascii=False)
        prompt = f"历史对话：{history_str}{menu_ctx}\n当前请求：{utterance}"

        try:
            stream = await client.chat.completions.create(
                model=settings.LLM_MAIN_MODEL,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                temperature=0.3, max_tokens=800, stream=True,
            )
            full_text = ""
            async for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    full_text += delta
                    yield json.dumps({"token": delta, "done": False}, ensure_ascii=False)
            yield json.dumps({"token": "", "done": True, "full_text": full_text, "citations": citations}, ensure_ascii=False)
        except Exception as e:
            yield json.dumps({"token": f"[服务异常: {e}]", "done": True}, ensure_ascii=False)

    def _fallback_response(self, utterance: str, session_state: dict, current_menu: Optional[list[dict]]) -> AsyncGenerator[str, None]:
        """LLM unavailable fallback."""
        responses = {"追加忌口": "已记录新的忌口要求，正在重新筛选菜品…", "换菜": "已收到换菜请求，正在为您匹配合适的替代菜品…", "推翻": "已否决当前方案，正在重新规划整桌菜单…"}
        for key, resp in responses.items():
            if key in utterance:
                yield json.dumps({"token": resp, "done": True}, ensure_ascii=False)
                return
        yield json.dumps({"token": "已收到您的请求，请稍后查看更新后的菜单方案。", "done": True}, ensure_ascii=False)

    @staticmethod
    def _build_query(profile: dict, meal_type: str) -> str:
        parts = [meal_type]
        if profile.get("chronic"):
            parts.extend(profile["chronic"])
        if profile.get("preferences"):
            parts.extend(str(profile["preferences"].get("likes", "")))
        return " ".join(filter(None, parts)) or meal_type

    @staticmethod
    def _build_multi_query(profiles: list[dict]) -> str:
        tags = set()
        for p in profiles:
            tags.update(p.get("chronic", []))
            tags.update(str(p.get("preferences", {}).get("likes", "")).split())
        return " ".join(tags) if tags else "中式宴席"

    @staticmethod
    def _compute_total(dishes: list[dict]) -> dict:
        totals = {"calories": 0, "protein": 0, "fat": 0, "carbs": 0, "purine": 0}
        for d in dishes:
            n = d.get("nutrition", {})
            for k in totals:
                totals[k] += n.get(k, 0)
        return {k: round(v, 1) for k, v in totals.items()}

    @staticmethod
    def _per_person_nutrition(dishes: list[dict], n_people: int) -> dict:
        total = RagRecommender._compute_total(dishes)
        factor = 1 / max(n_people, 1)
        return {k: round(v * factor, 1) for k, v in total.items()}

    async def _llm_select(self, candidates: list[dict], profile: dict, target_cal: int, top_k: int) -> list[dict]:
        """Use LLM to rank and select from pre-filtered candidates."""
        client = await self._get_client()
        if not client:
            return self._heuristic_select(candidates, profile, target_cal, top_k)

        context_lines = []
        for i, c in enumerate(candidates[:min(len(candidates), 30)]):
            n = c.get("nutrition", {})
            context_lines.append(f"[{i}] {c['name']} 分类={c.get('category','')} 热量={n.get('calories','?')}kcal 蛋白={n.get('protein','?')}g 食材={','.join(c.get('ingredients',[]))}")
        context = "\n".join(context_lines)
        profile_summary = f"年龄={profile.get('age','?')}, 性别={profile.get('sex','?')}, 慢性={profile.get('chronic',[])}, 目标热量={target_cal}kcal"
        prompt = f"候选菜品：\n{context}\n\n用户：{profile_summary}\n请选出最合适的{top_k}道菜，返回JSON: {{\"indices\": [0,2,5]}}"
        try:
            resp = await client.chat.completions.create(model=settings.LLM_LIGHT_MODEL, messages=[{"role": "user", "content": prompt}], temperature=0.1, max_tokens=100)
            m = re.search(r"\{.*\}", resp.choices[0].message.content or "{}", re.DOTALL)
            if m:
                parsed = json.loads(m.group())
                indices = parsed.get("indices", [])
                return [candidates[i] for i in indices if 0 <= i < len(candidates)]
        except Exception:
            pass
        return self._heuristic_select(candidates, profile, target_cal, top_k)

    @staticmethod
    def _heuristic_select(candidates: list[dict], profile: dict, target_cal: int, top_k: int) -> list[dict]:
        """Fallback: pick by calorie proximity and category diversity."""
        avg_cal = target_cal / max(top_k, 1)
        ranked = sorted(candidates, key=lambda r: abs(r.get("nutrition", {}).get("calories", 300) - avg_cal))
        categories_seen: set[str] = set()
        final: list[dict] = []
        for r in ranked:
            if len(final) >= top_k:
                break
            cat = r.get("category", "other")
            cat_count = sum(1 for f in final if f.get("category") == cat)
            if cat not in categories_seen or cat_count < 2:
                final.append(r)
                categories_seen.add(cat)
        return final


_instance: Optional[RagRecommender] = None


def get_recommender() -> RagRecommender:
    global _instance
    if _instance is None:
        _instance = RagRecommender()
    return _instance
