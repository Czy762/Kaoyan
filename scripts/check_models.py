"""列出当前 LLM_API_BASE + LLM_API_KEY 实际可用的模型（诊断 model_not_found 用）。
容器内跑：docker compose exec backend python /app/scripts/check_models.py
"""
import os
import json
import sys

BASE = (os.getenv("LLM_API_BASE") or os.getenv("OPENAI_API_BASE") or "").rstrip("/")
# LLM 调用的 key：compose 配的是 OPENAI_API_KEY，代码 config 映射到它（回退 LLM_API_KEY）
KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or ""
MAIN = os.getenv("LLM_MAIN_MODEL", "")
LIGHT = os.getenv("LLM_LIGHT_MODEL", "")

print(f"BASE   = {BASE}")
print(f"KEY    = {'已设置' if KEY else '(空)'}  (len={len(KEY)})")
print(f"MAIN   = {MAIN}  (configured)")
print(f"LIGHT  = {LIGHT}  (configured)")
if not BASE or not KEY:
    print("!! 缺少 LLM_API_BASE / OPENAI_API_KEY，无法查询")
    sys.exit(1)

try:
    import httpx
    r = httpx.get(f"{BASE}/models", headers={"Authorization": f"Bearer {KEY}"}, timeout=30)
    print(f"\nGET {BASE}/models -> HTTP {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        ids = [m.get("id") for m in data.get("data", [])]
        print(f"可用模型数: {len(ids)}")
        for i in ids:
            mark = ""
            if i == MAIN:
                mark = "  <-- LLM_MAIN_MODEL (当前配置)"
            elif i == LIGHT:
                mark = "  <-- LLM_LIGHT_MODEL (当前配置)"
            print(f"  {i}{mark}")
        # 给出建议
        avail = set(ids)
        print("\n=== 建议 ===")
        if MAIN not in avail:
            print(f"  LLM_MAIN_MODEL={MAIN} 不可用！")
            # 优先挑同名/最接近的
            cands = [i for i in ids if "agnes" in i.lower()]
            cands += [i for i in ids if i not in cands]
            if cands:
                print(f"  可改用（按可用性）: {', '.join(cands[:6])}")
        else:
            print(f"  LLM_MAIN_MODEL={MAIN} 可用 ✓")
    else:
        print("响应体:", r.text[:300])
except Exception as e:
    print(f"查询失败: {e}")
