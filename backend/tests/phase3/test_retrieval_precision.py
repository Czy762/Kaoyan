"""检索精度测试（阶段 3）——专业 IR 指标版。

基于可复现的 in-domain 基准（retrieval_benchmark.json，分层抽样真实文档 + 派生 query），
走线上 GET /api/knowledge/search（Milvus 向量 + BM25 兜底 + 关键词重排）评测召回质量。

专业指标（逐 query → 聚合 + Bootstrap 95% CI）：
    MRR          首位相关结果排名倒数
    Recall@k     相关文档召回率（本基准每 query 单 gold，=1/rank，无 gold 记 0）
    HitRate@k    二值命中（top-k 是否含 gold）
    Precision@k  top-k 中相关文档占比
    MAP          平均精度（单 gold 时 = MRR，仍列出以求完整）
    nDCG@k       归一化折损累计增益（binary 相关度；单 gold 时数值上贴近 MRR）
    P50/P95 ms   检索延迟

运行（宿主机 backend/ 目录）：
    py -3.9 -m pytest tests/phase3/test_retrieval_precision.py -v
    # 可选环境变量：BASE_URL USER PASS

产物（backend/tests/phase3/results/）：
    precision_per_query.csv        每条 query × top_k 明细
    precision_metrics.json         聚合指标 + 95% CI
    precision_topk_ablation.csv    各 top_k 均值（供出图）
"""
from __future__ import annotations

import csv
import json
import math
import os
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8001")
USERNAME = os.environ.get("USER", "loadtest_user_01")
PASSWORD = os.environ.get("PASS", "LoadTest@01")

HERE = Path(__file__).resolve().parent
BENCH_FILE = HERE / "retrieval_benchmark.json"
CASES_FILE = HERE / "retrieval_cases.json"
RESULTS_DIR = HERE / "results"
RESULTS_DIR.mkdir(exist_ok=True)
TOP_K_LIST = [5, 10, 20]
CURVE_KS = [1, 2, 3, 5, 10]          # 曲线用
MAX_QUERY_FOR_CURVE = 200            # 上限保护
N_BOOTSTRAP = 1000
BOOT_SEED = 2026


# ---------------------------------------------------------------------------
# 逐 query 指标
# ---------------------------------------------------------------------------

def _norm(d: Any) -> str:
    return str(d or "").strip()


def _ndcg_bin(rank: int | None, k: int) -> float:
    """binary 相关度 nDCG@k；rank=None 表示未命中。IDCG(k)=1/log2(2)=1.0。"""
    if rank is None or rank > k:
        return 0.0
    return 1.0 / math.log2(rank + 1)


@dataclass
class Q:
    qid: str
    query: str
    category: str
    gold: set[str]
    hits_doc: list[str] = field(default_factory=list)   # top-N 的 document_id
    hits_score: list[float] = field(default_factory=list)
    rank: int | None = None            # 首个 gold 的 1-based 排名（去重）
    latency_ms: int = 0


def _rank_and_metrics(q: Q, k: int) -> dict[str, float]:
    """给定 k，计算该 query 的各项指标。"""
    topk_docs = q.hits_doc[:k]
    uniq = set(topk_docs)
    hit = 1 if (uniq & q.gold) else 0
    if q.rank is not None and q.rank <= k:
        recall = 1.0          # 单 gold：命中即召回 1
        mrr = 1.0 / q.rank
        map_ = 1.0 / q.rank   # 单 gold MAP = MRR
        ndcg = _ndcg_bin(q.rank, k)
    else:
        recall = 0.0
        mrr = 0.0
        map_ = 0.0
        ndcg = 0.0
    precision = hit / k if k else 0.0
    return {"recall": recall, "mrr": mrr, "map": map_, "ndcg": ndcg,
            "hit": hit, "precision": precision}


# ---------------------------------------------------------------------------
# Bootstrap 95% CI
# ---------------------------------------------------------------------------

def bootstrap_ci(values: list[float], n_boot: int = N_BOOTSTRAP, seed: int = BOOT_SEED) -> tuple[float, float, float]:
    """返回 (mean, ci_low, ci_high)。"""
    if not values:
        return 0.0, 0.0, 0.0
    mean = sum(values) / len(values)
    rng = random.Random(seed)
    resamples = []
    for _ in range(n_boot):
        sample = [rng.choice(values) for _ in range(len(values))]
        resamples.append(sum(sample) / len(sample))
    resamples.sort()
    lo = resamples[int(0.025 * n_boot)]
    hi = resamples[min(int(0.975 * n_boot), n_boot - 1)]
    return round(mean, 4), round(lo, 4), round(hi, 4)


# ---------------------------------------------------------------------------
# 用例加载
# ---------------------------------------------------------------------------

def load_queries() -> tuple[list[Q], str]:
    """优先用基准，回退到手工用例。返回 (list, 数据来源名)。"""
    if BENCH_FILE.exists():
        data = json.loads(BENCH_FILE.read_text(encoding="utf-8"))
        cases = data.get("cases", [])
        src = f"benchmark(n={len(cases)})"
        out = []
        for c in cases:
            gold = {_norm(g) for g in (c.get("gold_doc_ids") or []) if _norm(g)}
            if not gold:
                continue
            out.append(Q(c.get("id", ""), c.get("query", ""),
                         c.get("category", ""), gold, [], []))
        return out, src
    data = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    out = []
    for c in data:
        gold = {_norm(g) for g in (c.get("gold_doc_ids") or []) if _norm(g)}
        if not gold or any("<" in g for g in gold):
            continue
        out.append(Q(c.get("id", ""), c.get("query", ""), c.get("category", ""),
                     gold, [], []))
    return out, "cases"


# ---------------------------------------------------------------------------
# token
# ---------------------------------------------------------------------------

def _get_token() -> str:
    with httpx.Client(base_url=BASE_URL, timeout=30) as c:
        r = c.post("/api/auth/login", json={"username": USERNAME, "password": PASSWORD})
        if r.status_code == 200:
            return r.json()["access_token"]
        r2 = c.post("/api/auth/register",
                    json={"username": USERNAME, "password": PASSWORD,
                          "display_name": f"压测用户 {USERNAME}"})
        if r2.status_code == 200 and r2.json().get("access_token"):
            return r2.json()["access_token"]
        raise RuntimeError(f"无法获取 token: login={r.status_code} reg={r2.status_code}")


@pytest.fixture(scope="module")
def client() -> httpx.Client:
    c = httpx.Client(base_url=BASE_URL, timeout=90,
                     headers={"Authorization": f"Bearer {_get_token()}"})
    yield c
    c.close()


@pytest.fixture(scope="module")
def queries():
    qs, src = load_queries()
    return qs[:MAX_QUERY_FOR_CURVE], src


# ---------------------------------------------------------------------------
# HTTP 检索
# ---------------------------------------------------------------------------

def _search(client: httpx.Client, query: str, top_k: int,
            category: str | None) -> tuple[list[dict], int]:
    params: dict[str, Any] = {"query": query, "top_k": top_k}
    if category:
        params["category"] = category
    t0 = time.perf_counter()
    r = client.get("/api/knowledge/search", params=params)
    lat = int((time.perf_counter() - t0) * 1000)
    if r.status_code != 200:
        print(f"[WARN] search {r.status_code}: {r.text[:150]}")
        return [], lat
    return r.json().get("results", []), lat


def _fetch_all(client, qs: list[Q]) -> None:
    """一次拉 top=max(TOP_K_LIST)+曲线用 的命中，算好 rank。"""
    n = max(max(TOP_K_LIST), max(CURVE_KS))
    for q in qs:
        use_cat = q.category if q.category not in ("低相关", "文档级") else None
        hits, lat = _search(client, q.query, n, use_cat)
        q.hits_doc = [_norm(h.get("document_id")) for h in hits]
        q.hits_score = [float(h.get("score", 0) or 0) for h in hits]
        q.latency_ms = lat
        uniq = []
        for d in q.hits_doc:
            if d not in uniq:
                uniq.append(d)
        q.rank = None
        for i, d in enumerate(uniq, start=1):
            if d in q.gold:
                q.rank = i
                break


# ---------------------------------------------------------------------------
# 主测试
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_precision_professional(client, queries):
    qs, src = queries
    if not qs:
        pytest.skip("无可用检索基准/用例")

    _fetch_all(client, qs)

    # 逐 query × 曲线 k
    per_query_rows: list[dict] = []
    for q in qs:
        for k in CURVE_KS:
            m = _rank_and_metrics(q, k)
            per_query_rows.append({
                "qid": q.qid, "query": q.query, "category": q.category,
                "top_k": k, "rank": q.rank, **m,
                "latency_ms": q.latency_ms,
            })

    csv_path = RESULTS_DIR / "precision_per_query.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["qid", "query", "category", "top_k", "rank",
                    "recall", "mrr", "map", "ndcg", "hit", "precision", "latency_ms"])
        for r in per_query_rows:
            w.writerow([r["qid"], r["query"], r["category"], r["top_k"], r["rank"],
                       r["recall"], r["mrr"], r["map"], r["ndcg"], r["hit"],
                       r["precision"], r["latency_ms"]])

    # 聚合（曲线 + 报告档）
    def agg_for_k(k: int) -> dict[str, Any]:
        vals = []
        for q in qs:
            m = _rank_and_metrics(q, k)
            vals.append(m)
        mrr_series = [m["mrr"] for m in vals]
        ndcg_series = [m["ndcg"] for m in vals]
        rec_series = [m["recall"] for m in vals]
        hit_series = [m["hit"] for m in vals]
        pre_series = [m["precision"] for m in vals]
        return {
            "top_k": k,
            "n": len(vals),
            "mrr": round(sum(mrr_series) / len(vals), 4),
            "mrr_ci95": bootstrap_ci(mrr_series),
            "recall": round(sum(rec_series) / len(vals), 4),
            "hit_rate": round(sum(hit_series) / len(vals), 4),
            "precision": round(sum(pre_series) / len(vals), 4),
            "ndcg": round(sum(ndcg_series) / len(vals), 4),
            "ndcg_ci95": bootstrap_ci(ndcg_series),
            "map": round(sum(m["map"] for m in vals) / len(vals), 4),
        }

    curve = [agg_for_k(k) for k in CURVE_KS]

    # 报告档（top_k in TOP_K_LIST）
    ablation = [agg_for_k(k) for k in TOP_K_LIST]

    # 写 ablation CSV（供出图，列对齐旧格式 + 新指标）
    abl_csv = RESULTS_DIR / "precision_topk_ablation.csv"
    with open(abl_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["top_k", "avg_mrr", "avg_recall", "avg_hit_rate",
                    "avg_precision", "avg_ndcg", "avg_map", "n_gold"])
        for a in ablation:
            w.writerow([a["top_k"], a["mrr"], a["recall"], a["hit_rate"],
                        a["precision"], a["ndcg"], a["map"], a["n"]])

    # 写 metrics JSON
    metrics = {
        "source": src,
        "n_queries": len(qs),
        "n_docs": len({g for q in qs for g in q.gold}),
        "category_dist": _cat_dist(qs),
        "curves": curve,
        "report_topk": ablation,
        "note": "单 gold 文档基准：MAP=nDCG 数值上贴近 MRR；CI 为 Bootstrap(1000, 95%)。",
    }
    (RESULTS_DIR / "precision_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n===== 检索精度（专业 IR 指标，线上检索路径）=====")
    print(f"数据来源: {src}  query={metrics['n_queries']}  "
          f"分布={metrics['category_dist']}")
    print(f"{'k':>3} {'MRR':>8} {'Recall':>8} {'HitRate':>8} "
          f"{'P':>7} {'nDCG':>7} {'MAP':>7}  MRR_CI95")
    for a in ablation:
        lo, hi = a["mrr_ci95"][1], a["mrr_ci95"][2]
        print(f"{a['top_k']:>3} {a['mrr']:>8.3f} {a['recall']:>8.3f} "
              f"{a['hit_rate']:>8.3f} {a['precision']:>7.3f} {a['ndcg']:>7.3f} "
              f"{a['map']:>7.3f}  [{lo:.3f},{hi:.3f}]")
    assert csv_path.exists() and abl_csv.exists()


def _cat_dist(qs: list[Q]) -> dict[str, int]:
    out: dict[str, int] = {}
    for q in qs:
        out[q.category] = out.get(q.category, 0) + 1
    return out
