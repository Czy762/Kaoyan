"""加大 token 预算重测，确认模型真出内容（排除空响应假阳性）。
用法：docker compose exec backend python /app/scripts/check_chat2.py <model>
"""
import os
import sys

BASE = (os.getenv("LLM_API_BASE") or os.getenv("OPENAI_API_BASE") or "").rstrip("/")
KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or ""
model = sys.argv[1]

import httpx
r = httpx.post(
    f"{BASE}/chat/completions",
    headers={"Authorization": f"Bearer {KEY}"},
    json={
        "model": model,
        "messages": [{"role": "user", "content": "用一句中文简短说明：考研数学里'导数'的定义。"}],
        "max_tokens": 120,
    },
    timeout=60,
)
print(f"{model} -> HTTP {r.status_code}")
if r.status_code == 200:
    data = r.json()
    ch = data.get("choices", [{}])
    content = ch[0].get("message", {}).get("content", "") if ch else ""
    usage = data.get("usage", {})
    finish = ch[0].get("finish_reason", "?") if ch else "?"
    print(f"finish_reason={finish} usage={usage}")
    print(f"content({len(content)}字): {content[:200]!r}")
else:
    print("body:", r.text[:200])
