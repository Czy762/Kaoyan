"""并发用户量压测（阶段 3）。

对 POST /api/conversations/{id}/turns（SSE 流式端点）做阶梯并发压测，
采集 QPS、P50/P95/P99 延迟、TTFB（首 SSE 帧时间）、错误率，落盘 CSV。
需要真实运行环境（compose 起全栈 + 已导入知识库 + 后端 8001 可访问）。

运行方式（在 backend/ 目录）：
    cd backend
    python -m pytest tests/phase3/test_concurrency.py -v

    # 自定义环境与并发档位（覆盖默认值）：
    BASE_URL=http://localhost:8001 USER=admin PASS=Admin@123 CONC=1,10,50,100,200 \
    TURNS=5 python -m pytest tests/phase3/test_concurrency.py -v

    # 纯独立跑（不走 pytest）：
    python tests/phase3/test_concurrency.py

结果落盘（backend/tests/phase3/results/）：
    concurrency_levels.csv    各并发档位 QPS/P50/P95/P99/错误率
    concurrency_ttfb.csv      每次请求 TTFB + 总延迟明细
"""
from __future__ import annotations

import asyncio
import csv
import os
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest

# ---- 环境变量（可覆盖）----
BASE_URL = os.environ.get("BASE_URL", "http://localhost:8001")
USERNAME = os.environ.get("USER", "loadtest_user_01")
PASSWORD = os.environ.get("PASS", "LoadTest@01")
CONCURRENCY_LEVELS = [int(x) for x in os.environ.get("CONC", "1,10,50,100,200").split(",")]
TURNS_PER_USER = int(os.environ.get("TURNS", "5"))

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------

def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return sorted_vals[f]
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def _login_sync(base_url: str, username: str, password: str) -> str:
    """同步拿 JWT：先尝试登录，账号不存在则注册再登录（幂等，压测重跑不报错）。"""
    import requests
    sess = requests.Session()
    r = sess.post(
        f"{base_url}/api/auth/login",
        json={"username": username, "password": password},
        timeout=15,
    )
    if r.status_code != 200:
        # 账号不存在或密码不符 → 注册（register 成功即返回 token）
        print(f"[setup] login failed ({r.status_code})，尝试注册 {username}")
        reg = sess.post(
            f"{base_url}/api/auth/register",
            json={"username": username, "password": password,
                  "display_name": f"压测用户 {username}"},
            timeout=15,
        )
        if reg.status_code == 200 and reg.json().get("access_token"):
            token = reg.json()["access_token"]
        else:
            # 已存在但密码不同 → 重新登录一次
            r = sess.post(f"{base_url}/api/auth/login",
                          json={"username": username, "password": password}, timeout=15)
            r.raise_for_status()
            token = r.json()["access_token"]
    else:
        token = r.json()["access_token"]
    if not token:
        raise RuntimeError("未获取到 access_token")
    return token


@dataclass
class RequestResult:
    user_idx: int
    turn_idx: int
    status: int
    ttfb_ms: float
    total_ms: float
    error: str = ""
    ok: bool = True


def _make_message(turn_idx: int) -> str:
    """不同 query，避免命中 300s 检索缓存导致结果失真。"""
    pool = [
        "帮我讲解一下极限的定义和计算",
        "考研英语阅读题的做题技巧有哪些？",
        "马原中量变引起质变的原理怎么理解？",
        "408 中快排的时间复杂度为什么是 O(n log n)？",
        "特征值与特征向量的几何意义是什么？",
        "考研数学二级曲线积分的计算方法",
        "矩阵对角化的充要条件",
        "如何规划考研数学基础阶段的复习？",
        "考研政治史纲中五四运动的历史意义",
        "英语写作里表达转折的常用短语有哪些",
    ]
    return pool[(turn_idx + int(time.time()) % 100) % len(pool)]


# ---------------------------------------------------------------------------
# 单用户 worker：维持一个 conversation，发起多轮 SSE
# ---------------------------------------------------------------------------

async def _run_user(client: httpx.AsyncClient, token: str, user_idx: int, turns: int,
                    results: list[RequestResult]) -> None:
    conv_id = f"loadtest-{user_idx}-{int(time.time())}"
    headers = {"Authorization": f"Bearer {token}"}
    for t in range(turns):
        payload = {"message": _make_message(t), "profile_ids": []}
        t0 = time.perf_counter()
        ttfb_ms = -1.0
        err = ""
        status = 0
        ok = True
        try:
            async with client.stream(
                "POST", f"{BASE_URL}/api/conversations/{conv_id}/turns",
                json=payload, headers=headers,
            ) as resp:
                status = resp.status_code
                async for raw_line in resp.aiter_lines():
                    if not raw_line:
                        continue
                    if ttfb_ms < 0 and raw_line.startswith("event:"):
                        ttfb_ms = (time.perf_counter() - t0) * 1000.0
                    if "event: completed" in raw_line or "event: error" in raw_line:
                        break
                if status >= 400:
                    ok = False
                    err = f"HTTP {status}"
        except Exception as e:
            ok = False
            err = str(e)[:200]
        total_ms = (time.perf_counter() - t0) * 1000.0
        results.append(RequestResult(user_idx, t, status, ttfb_ms, total_ms, err, ok))


# ---------------------------------------------------------------------------
# 单个并发档位
# ---------------------------------------------------------------------------

async def _run_level(level: int, token: str, turns_per_user: int) -> dict:
    results: list[RequestResult] = []
    limits = httpx.Limits(max_connections=level * 2, max_keepalive_connections=level)
    timeout = httpx.Timeout(120.0, connect=15.0)
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}, limits=limits, timeout=timeout,
    ) as client:
        t0 = time.perf_counter()
        await asyncio.gather(*[_run_user(client, token, i, turns_per_user, results)
                               for i in range(level)])
        wall_s = time.perf_counter() - t0

    ok_results = [r for r in results if r.ok]
    err_results = [r for r in results if not r.ok]
    latencies = sorted(r.total_ms for r in results if r.total_ms > 0)
    ttfbs = sorted(r.ttfb_ms for r in results if r.ttfb_ms > 0)

    qps = (level * turns_per_user) / wall_s if wall_s > 0 else 0.0
    metrics = {
        "concurrency": level,
        "turns_per_user": turns_per_user,
        "total_requests": len(results),
        "qps": round(qps, 2),
        "wall_s": round(wall_s, 2),
        "ok": len(ok_results),
        "error": len(err_results),
        "error_rate": round(len(err_results) / len(results), 4) if results else 0.0,
        "p50_ms": round(_percentile(latencies, 50), 1) if latencies else 0,
        "p95_ms": round(_percentile(latencies, 95), 1) if latencies else 0,
        "p99_ms": round(_percentile(latencies, 99), 1) if latencies else 0,
        "max_ms": round(max(latencies), 1) if latencies else 0,
        "ttfb_p50_ms": round(_percentile(ttfbs, 50), 1) if ttfbs else 0,
        "ttfb_p95_ms": round(_percentile(ttfbs, 95), 1) if ttfbs else 0,
    }

    detail_path = RESULTS_DIR / "concurrency_ttfb.csv"
    write_header = not detail_path.exists()
    with open(detail_path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if write_header:
            w.writerow(["level", "user_idx", "turn_idx", "status",
                        "ttfb_ms", "total_ms", "error", "ok"])
        for r in results:
            w.writerow([level, r.user_idx, r.turn_idx, r.status,
                        round(r.ttfb_ms, 1), round(r.total_ms, 1), r.error, r.ok])

    print(f"\n[并发={level}] QPS={metrics['qps']}  P50={metrics['p50_ms']}ms "
          f"P95={metrics['p95_ms']}ms P99={metrics['p99_ms']}ms "
          f"err_rate={metrics['error_rate']}  TTFB_p50={metrics['ttfb_p50_ms']}ms")
    return metrics


# ---------------------------------------------------------------------------
# pytest 入口
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_concurrency_stress():
    print(f"\n>>> 压测目标 {BASE_URL}  并发档位 {CONCURRENCY_LEVELS}  每用户 {TURNS_PER_USER} 轮")
    token = await asyncio.to_thread(_login_sync, BASE_URL, USERNAME, PASSWORD)
    levels_csv = RESULTS_DIR / "concurrency_levels.csv"
    header_written = not levels_csv.exists()
    for level in CONCURRENCY_LEVELS:
        m = await _run_level(level, token, TURNS_PER_USER)
        with open(levels_csv, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            if header_written:
                w.writerow([
                    "concurrency", "turns_per_user", "total_requests", "qps", "wall_s",
                    "ok", "error", "error_rate",
                    "p50_ms", "p95_ms", "p99_ms", "max_ms",
                    "ttfb_p50_ms", "ttfb_p95_ms",
                ])
            w.writerow([
                m["concurrency"], m["turns_per_user"], m["total_requests"], m["qps"], m["wall_s"],
                m["ok"], m["error"], m["error_rate"],
                m["p50_ms"], m["p95_ms"], m["p99_ms"], m["max_ms"],
                m["ttfb_p50_ms"], m["ttfb_p95_ms"],
            ])
        header_written = False
    assert levels_csv.exists()


if __name__ == "__main__":
    asyncio.run(test_concurrency_stress())
