"""诊断：数学 query 在「科内隔离」vs「全库混检」下的排序差异，判断政治数据是否挤压。

宿主机跑（backend/ 目录）：
    py -3.9 scripts/diag_rank.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import httpx

BASE = "http://localhost:8001"
BENCH = Path(__file__).resolve().parent.parent / "tests" / "phase3" / "retrieval_benchmark.json"


def _token() -> str:
    with httpx.Client(base_url=BASE, timeout=30) as c:
        r = c.post("/api/auth/login", json={"username": "loadtest_user_01", "password": "LoadTest@01"})
        if r.status_code == 200:
            return r.json()["access_token"]
        r2 = c.post("/api/auth/register", json={"username": "loadtest_user_01", "password": "LoadTest@01",
                                                 "display_name": "压测用户"})
        return r2.json()["access_token"]


def _rank(top_docs: list[str], gold: set[str]) -> int:
    for i, d in enumerate(top_docs, start=1):
        if d in gold:
            return i
    return 99


def main() -> None:
    bench = json.loads(BENCH.read_text(encoding="utf-8"))
    cases = [c for c in bench["cases"] if c.get("category") in ("数学", "专业课")]
    tok = _token()
    hdrs = {"Authorization": f"Bearer {tok}"}

    with httpx.Client(base_url=BASE, timeout=60, headers=hdrs) as c:
        for cat in ("数学", "专业课"):
            cat_cases = [x for x in cases if x.get("category") == cat]
            scoped_top2 = 0
            full_top2 = 0
            full_cat_counter: Counter = Counter()
            examples = []
            for case in cat_cases:
                gold = set(case.get("gold_doc_ids") or [])
                # 科内隔离
                r1 = c.get("/api/knowledge/search", params={"query": case["query"], "top_k": 5, "category": cat})
                top1 = [h.get("document_id") for h in r1.json().get("results", [])]
                rk1 = _rank(top1, gold)
                if rk1 <= 2:
                    scoped_top2 += 1
                # 全库混检（模拟真实对话链路）
                r2 = c.get("/api/knowledge/search", params={"query": case["query"], "top_k": 5})
                res2 = r2.json().get("results", [])
                top2 = [h.get("document_id") for h in res2]
                rk2 = _rank(top2, gold)
                if rk2 <= 2:
                    full_top2 += 1
                for h in res2:
                    full_cat_counter[h.get("category", "?")] += 1
                if rk1 <= 2 and rk2 > 2:
                    examples.append((case["query"], rk1, rk2,
                                     [h.get("guide_name") for h in res2[:2]],
                                     [h.get("category") for h in res2[:2]]))
            n = len(cat_cases)
            print(f"\n=== {cat}（N={n}）===")
            print(f"  科内检索 top-2 命中: {scoped_top2}/{n} ({scoped_top2/n:.2f})")
            print(f"  全库混检 top-2 命中: {full_top2}/{n} ({full_top2/n:.2f})")
            print(f"  全库 top5 各科占比: {dict(full_cat_counter)}")
            print(f"  「科内命中但全库被挤出前2」的 case: {len(examples)}")
            for q, rk1, rk2, names, cats in examples[:4]:
                print(f"    {q[:30]}...  科内rank={rk1} 全库rank={rk2}  全库top2={names} {cats}")


if __name__ == "__main__":
    main()
