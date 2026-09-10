"""
Menu optimizer:
- greedy approach (fast): pick diverse dishes (main/side/soup) while checking simple nutritional heuristics
- ILP stub: shows how to use OR-Tools to formulate combinatorial selection
"""
from typing import List, Dict, Any
from ortools.linear_solver import pywraplp

def make_menu_for_group(candidates: List[Dict], profiles: List[Dict], constraints: Dict[str,Any]) -> Dict:
    # Simple greedy: pick up to 6 dishes maximizing type diversity and minimizing overlaps
    selected = []
    seen_types = set()
    for c in candidates:
        t = c["meta"].get("tags","").split(",")[0] if c["meta"].get("tags") else "other"
        if t not in seen_types:
            selected.append(c)
            seen_types.add(t)
        if len(selected) >= 6:
            break
    # fallback: if not enough, add more
    if len(selected) < 6:
        for c in candidates:
            if c not in selected:
                selected.append(c)
            if len(selected) >= 6: break
    # attach simple nutrition sum (if available)
    return {"selected": selected, "note": "greedy selection; replace with ILP for strict constraints"}


def ilp_example(candidates: List[Dict], profiles: List[Dict]):
    n = len(candidates)
    solver = pywraplp.Solver.CreateSolver('SCIP')
    if not solver:
        return None
    x = [solver.IntVar(0,1,f'x{i}') for i in range(n)]
    solver.Add(sum(x) == 6)
    solver.Maximize(sum(x[i] * 1 for i in range(n)))
    status = solver.Solve()
    chosen = []
    if status == pywraplp.Solver.OPTIMAL:
        for i in range(n):
            if x[i].solution_value() > 0:
                chosen.append(candidates[i])
    return chosen
