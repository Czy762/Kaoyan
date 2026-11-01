"""验证指定模型 chat.completions 能否出 token（诊断用）。
容器内跑：docker compose exec backend python /app/scripts/check_chat.py [model]
默认测 LLM_MAIN_MODEL。
"""
import os
import sys
import json

BASE = (os.getenv("LLM_API_BASE") or os.getenv("OPENAI_API_BASE") or "").rstrip("/")
KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or ""
model = sys.argv[1] if len(sys.argv) > 1 else os.getenv("LLM_MAIN_MODEL", "")

print(f"model = {model}")
if not BASE or not KEY:
    print("!! 缺少 BASE / KEY")
    sys.exit(1)

try:
    import httpx
    r = httpx.post(
        f"{BASE}/chat/completions",
        headers={"Authorization": f"Bearer {KEY}"},
        json={"model": model, "messages": [{"role": "user", "content": "只回复两个字：收到"}], "max_tokens": 16},
        timeout=40,
    )
    print(f"HTTP {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        reply = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        print(f"OK -> 模型响应: {reply!r}")
    else:
        print("失败响应体:", r.text[:300])
except Exception as e:
    print(f"异常: {e}")
