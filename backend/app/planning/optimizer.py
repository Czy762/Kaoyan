"""Optional CP-SAT selection with a deterministic safety-preserving fallback."""
from __future__ import annotations

from collections import Counter


class MenuOptimizer:
    VERSION = "menu-optimizer-v1"

    def select(
        self, *, scores: dict[str, float], features: dict[str, dict[str, str]], count: int
    ) -> tuple[list[str], str]:
        if not scores or count <= 0:
            return [], "none"
        try:
            return self._cp_sat(scores, features, min(count, len(scores))), "cp-sat"
        except (ImportError, ModuleNotFoundError):
            return self._heuristic(scores, features, min(count, len(scores))), "deterministic-heuristic"
        except Exception:
            return self._heuristic(scores, features, min(count, len(scores))), "deterministic-heuristic"

    def _cp_sat(self, scores, features, count):
        from ortools.sat.python import cp_model

        ids = sorted(scores)
        model = cp_model.CpModel()
        chosen = {recipe_id: model.new_bool_var(f"choose_{index}") for index, recipe_id in enumerate(ids)}
        model.add(sum(chosen.values()) == count)
        objective = [round(scores[recipe_id] * 1000) * chosen[recipe_id] for recipe_id in ids]
        for feature_name in ("protein_kind", "temperature", "method", "food_group"):
            values = sorted({features[recipe_id].get(feature_name, "unknown") for recipe_id in ids})
            for value in values:
                members = [chosen[recipe_id] for recipe_id in ids if features[recipe_id].get(feature_name, "unknown") == value]
                if len(members) > 1:
                    excess = model.new_int_var(0, count, f"excess_{feature_name}_{len(objective)}")
                    model.add(excess >= sum(members) - 1)
                    objective.append(-120 * excess)
        model.maximize(sum(objective))
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return []
        return [recipe_id for recipe_id in ids if solver.value(chosen[recipe_id])]

    @staticmethod
    def _heuristic(scores, features, count):
        selected: list[str] = []
        seen: dict[str, Counter] = {name: Counter() for name in ("protein_kind", "temperature", "method", "food_group")}
        remaining = set(scores)
        while remaining and len(selected) < count:
            def adjusted(recipe_id: str):
                penalty = sum(
                    seen[name][features[recipe_id].get(name, "unknown")] * 0.12
                    for name in seen
                )
                return scores[recipe_id] - penalty, recipe_id

            chosen = max(remaining, key=adjusted)
            selected.append(chosen)
            remaining.remove(chosen)
            for name in seen:
                seen[name][features[chosen].get(name, "unknown")] += 1
        return selected
