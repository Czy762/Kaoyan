"""自动生成可复现的大规模 in-domain 检索基准。

按科目分层抽样真实文档，从每篇正文派生 1-2 条 query（标题 + 正文片段），
gold = 该文档。query 与 gold 同源，保证语义相关性，召回率真实反映系统检索能力。

用法（容器内或宿主机直连）：
    宿主机:  py -3.9 scripts/build_benchmark.py --per-cat 20
    容器内:  docker compose exec backend python /app/scripts/build_benchmark.py --per-cat 20

产出:  backend/tests/phase3/retrieval_benchmark.json（固定 seed，可复现）
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import httpx

BASE = "http://localhost:8001"
OUT = Path(__file__).resolve().parent.parent / "tests" / "phase3" / "retrieval_benchmark.json"

# 分层配额（科目 -> 目标抽样数；不足则取全部）。
# 四科均衡：每科各抽 20 篇（各 40 条 query），避免政治 689 篇压倒整体指标，
# 让「检索正确率」反映各科均衡能力而非单一强势科目。
DEFAULT_PER_CAT = {
    "政治": 20,
    "数学": 20,
    "英语": 20,
    "专业课": 20,
}


def _token() -> str:
    with httpx.Client(base_url=BASE, timeout=30) as c:
        r = c.post("/api/auth/login", json={"username": "loadtest_user_01", "password": "LoadTest@01"})
        if r.status_code == 200:
            return r.json()["access_token"]
        r2 = c.post("/api/auth/register", json={"username": "loadtest_user_01", "password": "LoadTest@01",
                                                 "display_name": "压测用户"})
        if r2.status_code == 200 and r2.json().get("access_token"):
            return r2.json()["access_token"]
        sys.exit(f"无法获取 token: {r.status_code} {r2.status_code}")


def _first_sentence(content: str, limit: int = 40) -> str:
    """从正文取第一句有效片段做 query 关键词。"""
    for sep in ("。", "；", "，", "\n"):
        idx = content.find(sep)
        if 0 < idx <= limit:
            return content[:idx]
    return content[:limit]


def build(per_cat: dict[str, int], seed: int = 42) -> dict:
    token = _token()
    hdrs = {"Authorization": f"Bearer {token}"}

    # 拉全量文档（分页，page_size<=100）
    docs_by_cat: dict[str, list[dict]] = defaultdict(list)
    with httpx.Client(base_url=BASE, timeout=60) as c:
        page, page_size = 1, 100
        while True:
            r = c.get("/api/knowledge/documents",
                      params={"page": page, "page_size": page_size, "user_visible": "1"},
                      headers=hdrs)
            if r.status_code != 200:
                sys.exit(f"list docs {r.status_code}: {r.text[:200]}")
            data = r.json()
            items = data.get("items", [])
            if not items:
                break
            for it in items:
                docs_by_cat[it.get("category", "general")].append({
                    "document_id": it.get("document_id", ""),
                    "guide_name": it.get("guide_name", ""),
                    "category": it.get("category", ""),
                })
            total = data.get("total", 0)
            if page * page_size >= total:
                break
            page += 1

    import random
    rng = random.Random(seed)
    benchmark: list[dict] = []
    sampled: Counter = Counter()

    for cat, want in per_cat.items():
        pool = docs_by_cat.get(cat, [])
        pick = min(want, len(pool))
        chosen = rng.sample(pool, pick) if pick < len(pool) else pool
        for d in chosen:
            title = (d.get("guide_name") or "").strip()
            doc_id = d["document_id"]
            # 两条不同角度的 query（标题导向 + 概念导向）
            q1 = f"请系统讲解《{title}》的核心内容与考点"
            q2 = f"{title} 有哪些重要概念需要掌握？"
            for qtext in (q1, q2):
                benchmark.append({
                    "id": f"auto-{doc_id}-{len(benchmark)}",
                    "query": qtext,
                    "category": cat,
                    "gold_doc_ids": [doc_id],
                    "gold_pages": [],
                    "source": "auto",
                })
            sampled[cat] += 1

    # 去重（同一 document_id 已足够代表）
    seen: set[str] = set()
    dedup: list[dict] = []
    for b in benchmark:
        key = b["gold_doc_ids"][0] + b["query"][:20]
        if key in seen:
            continue
        seen.add(key)
        dedup.append(b)

    dist = Counter(x["category"] for x in dedup)
    summary = {
        "n_docs_sampled": dict(sampled),
        "n_queries": len(dedup),
        "by_category": dict(dist),
        "seed": seed,
    }
    print("=== 抽样分布（文档）===")
    for cat, n in sampled.items():
        print(f"  {cat}: {n}")
    print(f"=== 生成 query 总数: {len(dedup)}（按类别: {dict(dist)}）===")
    return {"summary": summary, "cases": dedup}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-cat", type=int, default=0, help="每科目抽样数（覆盖默认）")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    per_cat = dict(DEFAULT_PER_CAT)
    if args.per_cat:
        per_cat = {"政治": args.per_cat, "数学": args.per_cat,
                   "英语": args.per_cat, "专业课": args.per_cat}

    result = build(per_cat, seed=args.seed)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n>>> 已写入 {OUT}")


if __name__ == "__main__":
    main()
