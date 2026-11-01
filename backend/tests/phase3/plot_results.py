"""结果出图脚本（阶段 3）。

读取 tests/phase3/results/ 下的 CSV，用 matplotlib 生成论文可用 PNG 到同目录：

精度类（来自 test_retrieval_precision.py）：
    precision_recall_vs_topk.png        Recall@k / MRR / HitRate@k 随 top_k 曲线
    precision_rerank_ablation.png       开/关关键词重排的 MRR / Recall 对比柱状图

并发类（来自 test_concurrency.py）：
    concurrency_qps.png                 QPS 随并发数变化
    concurrency_latency.png             P50/P95/P99 延迟随并发数变化
    concurrency_ttfb.png                TTFB P50/P95 随并发数变化
    concurrency_error_rate.png          错误率随并发数变化

运行方式：
    cd backend
    python tests/phase3/plot_results.py            # 出全部存在的图
    python tests/phase3/plot_results.py precision # 仅精度类
    python tests/phase3/plot_results.py concurrency# 仅并发类

依赖：matplotlib（若缺失：pip install matplotlib）。
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# 论文风：中文字体 + 统一配色
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
PALETTE = {
    "recall": "#2563eb",
    "mrr": "#dc2626",
    "hit_rate": "#059669",
    "precision": "#7c3aed",
    "p50": "#059669",
    "p95": "#f59e0b",
    "p99": "#dc2626",
    "qps": "#2563eb",
    "ttfb_p50": "#f59e0b",
    "ttfb_p95": "#dc2626",
    "err_rate": "#dc2626",
    "on": "#2563eb",
    "off": "#9ca3af",
}

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _f(v: str) -> float:
    try:
        return float(v)
    except (ValueError, TypeError):
        return float("nan")


# ---------------------------------------------------------------------------
# 精度类
# ---------------------------------------------------------------------------

def _mean(vals: list[float]) -> float:
    vals = [v for v in vals if v == v]  # 去 NaN
    return sum(vals) / len(vals) if vals else 0.0


def plot_precision_recall_vs_topk() -> bool:
    """每 query × k 明细聚合出 Recall@k / MRR / HitRate@k / nDCG@k 曲线。"""
    path = RESULTS_DIR / "precision_per_query.csv"
    if not path.exists():
        print(f"[skip] {path} 不存在（先跑 test_retrieval_precision.py）")
        return False
    rows = _read_csv(path)
    by_k: dict[int, dict[str, list[float]]] = {}
    for r in rows:
        d = by_k.setdefault(int(r["top_k"]),
                            {"recall": [], "mrr": [], "hit": [], "ndcg": []})
        d["recall"].append(_f(r["recall"]))
        d["mrr"].append(_f(r["mrr"]))
        d["hit"].append(_f(r["hit"]))
        d["ndcg"].append(_f(r["ndcg"]))

    ks = sorted(by_k)
    recall = [_mean(by_k[k]["recall"]) for k in ks]
    mrr = [_mean(by_k[k]["mrr"]) for k in ks]
    hit = [_mean(by_k[k]["hit"]) for k in ks]
    ndcg = [_mean(by_k[k]["ndcg"]) for k in ks]

    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    ax.plot(ks, recall, marker="o", color=PALETTE["recall"], label="Recall@k")
    ax.plot(ks, mrr, marker="s", color=PALETTE["mrr"], label="MRR")
    ax.plot(ks, hit, marker="^", color=PALETTE["hit_rate"], label="HitRate@k")
    ax.plot(ks, ndcg, marker="D", color=PALETTE["precision"], label="nDCG@k")
    ax.set_xlabel("top_k")
    ax.set_ylabel("指标值")
    ax.set_title("检索精度随 top_k 变化（in-domain 基准）")
    ax.set_xticks(ks)
    ax.set_ylim(0, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend()
    out = RESULTS_DIR / "precision_recall_vs_topk.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"[ok] {out}")
    return True


def plot_precision_rerank_ablation() -> bool:
    """带 Bootstrap 95% 置信区间的 nDCG@k / MRR 随 top_k 柱状图。"""
    path = RESULTS_DIR / "precision_metrics.json"
    if not path.exists():
        print(f"[skip] {path} 不存在（先跑 test_retrieval_precision.py）")
        return False
    import json
    m = json.loads(path.read_text(encoding="utf-8"))
    curves = m.get("curves", [])
    if not curves:
        print("[skip] precision_metrics.json 无 curves")
        return False
    ks = [c["top_k"] for c in curves]
    ndcg = [c["ndcg"] for c in curves]
    mrr = [c["mrr"] for c in curves]
    nd_ci = [ (c["ndcg"] - c["ndcg_ci95"][1], c["ndcg_ci95"][2] - c["ndcg"]) for c in curves ]
    mr_ci = [ (c["mrr"] - c["mrr_ci95"][1], c["mrr_ci95"][2] - c["mrr"]) for c in curves ]
    n = curves[0].get("n", len(ks))

    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    x = range(len(ks))
    ax.bar([i - 0.2 for i in x], ndcg, width=0.4, color=PALETTE["precision"],
           yerr=[a[0] for a in nd_ci], capsize=4, label="nDCG@k", alpha=0.9)
    ax.bar([i + 0.2 for i in x], mrr, width=0.4, color=PALETTE["mrr"],
           yerr=[a[0] for a in mr_ci], capsize=4, label="MRR", alpha=0.9)
    for i, v in enumerate(ndcg):
        ax.text(i - 0.2, v + 0.01, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"k={k}" for k in ks])
    ax.set_ylabel("指标值（95% CI）")
    ax.set_title(f"nDCG / MRR 随 top_k（Bootstrap 95% CI，N={n} 查询）")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    out = RESULTS_DIR / "precision_metrics_ci.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"[ok] {out}")
    return True


# ---------------------------------------------------------------------------
# 并发类
# ---------------------------------------------------------------------------

def _concurrency_rows() -> list[dict[str, str]] | None:
    path = RESULTS_DIR / "concurrency_levels.csv"
    if not path.exists():
        print(f"[skip] {path} 不存在（先跑 test_concurrency.py）")
        return None
    rows = _read_csv(path)
    # 同一并发档位可能有多次运行，取最后一次（去重，按出现顺序保留末值）
    latest: dict[int, dict[str, str]] = {}
    for r in rows:
        latest[int(r["concurrency"])] = r
    return [latest[k] for k in sorted(latest)]


def plot_concurrency_qps() -> bool:
    rows = _concurrency_rows()
    if not rows:
        return False
    conc = [int(r["concurrency"]) for r in rows]
    qps = [_f(r["qps"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    ax.plot(conc, qps, marker="o", color=PALETTE["qps"], label="QPS")
    for c, q in zip(conc, qps):
        ax.annotate(f"{q}", (c, q), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xlabel("并发用户数")
    ax.set_ylabel("QPS")
    ax.set_title("QPS 随并发数变化")
    ax.set_xticks(conc)
    ax.grid(True, alpha=0.3)
    ax.legend()
    out = RESULTS_DIR / "concurrency_qps.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"[ok] {out}")
    return True


def plot_concurrency_latency() -> bool:
    rows = _concurrency_rows()
    if not rows:
        return False
    conc = [int(r["concurrency"]) for r in rows]
    p50 = [_f(r["p50_ms"]) for r in rows]
    p95 = [_f(r["p95_ms"]) for r in rows]
    p99 = [_f(r["p99_ms"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    ax.plot(conc, p50, marker="o", color=PALETTE["p50"], label="P50")
    ax.plot(conc, p95, marker="s", color=PALETTE["p95"], label="P95")
    ax.plot(conc, p99, marker="^", color=PALETTE["p99"], label="P99")
    ax.set_xlabel("并发用户数")
    ax.set_ylabel("总延迟 (ms)")
    ax.set_title("响应延迟分位数随并发数变化")
    ax.set_xticks(conc)
    ax.grid(True, alpha=0.3)
    ax.legend()
    out = RESULTS_DIR / "concurrency_latency.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"[ok] {out}")
    return True


def plot_concurrency_ttfb() -> bool:
    rows = _concurrency_rows()
    if not rows:
        return False
    conc = [int(r["concurrency"]) for r in rows]
    t50 = [_f(r.get("ttfb_p50_ms", 0)) for r in rows]
    t95 = [_f(r.get("ttfb_p95_ms", 0)) for r in rows]
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    ax.plot(conc, t50, marker="o", color=PALETTE["ttfb_p50"], label="TTFB P50")
    ax.plot(conc, t95, marker="s", color=PALETTE["ttfb_p95"], label="TTFB P95")
    ax.set_xlabel("并发用户数")
    ax.set_ylabel("首帧时间 TTFB (ms)")
    ax.set_title("首 token 时间 (TTFB) 随并发数变化")
    ax.set_xticks(conc)
    ax.grid(True, alpha=0.3)
    ax.legend()
    out = RESULTS_DIR / "concurrency_ttfb.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"[ok] {out}")
    return True


def plot_concurrency_error_rate() -> bool:
    rows = _concurrency_rows()
    if not rows:
        return False
    conc = [int(r["concurrency"]) for r in rows]
    err = [ _f(r["error_rate"]) * 100 for r in rows ]
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    bars = ax.bar([str(c) for c in conc], err, color=PALETTE["err_rate"], alpha=0.8)
    for b, e in zip(bars, err):
        ax.text(b.get_x() + b.get_width() / 2, e + 0.2, f"{e:.1f}%", ha="center", fontsize=9)
    ax.set_xlabel("并发用户数")
    ax.set_ylabel("错误率 (%)")
    ax.set_title("错误率随并发数变化")
    ax.grid(True, axis="y", alpha=0.3)
    out = RESULTS_DIR / "concurrency_error_rate.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"[ok] {out}")
    return True


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main() -> int:
    target = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    precision_fns = [plot_precision_recall_vs_topk, plot_precision_rerank_ablation]
    concurrency_fns = [
        plot_concurrency_qps, plot_concurrency_latency,
        plot_concurrency_ttfb, plot_concurrency_error_rate,
    ]
    if target in ("all", "precision"):
        for fn in precision_fns:
            fn()
    if target in ("all", "concurrency"):
        for fn in concurrency_fns:
            fn()
    print("\n图片输出目录:", RESULTS_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
