"""端到端验证 3 场景（SSE 打真实后端，统计意图 + citations 数量）。
宿主机跑：py -3.9 scripts/check_routes.py
期望：
  1 离题  -> off_topic, citations=0
  2 知识题 -> 知识类意图, citations<=2
  3 泛建议 -> general_qa, citations=0
"""
import json
import httpx

BASE = "http://localhost:8001"
CASES = [
    ("离题", "推荐几部好看的电视剧"),
    ("知识题", "政治里物质和运动那几个易混概念帮我理一下"),
    ("泛建议", "我该怎么平衡各科的复习时间"),
]


def _token() -> str:
    with httpx.Client(base_url=BASE, timeout=30) as c:
        r = c.post("/api/auth/login", json={"username": "loadtest_user_01", "password": "LoadTest@01"})
        if r.status_code == 200:
            return r.json()["access_token"]
        r2 = c.post("/api/auth/register", json={"username": "loadtest_user_01", "password": "LoadTest@01", "display_name": "压测用户"})
        return r2.json()["access_token"]


def _run(tok: str, label: str, msg: str) -> None:
    conv = f"conversation-route-{__import__('uuid').uuid4().hex[:8]}"
    hdrs = {"Authorization": f"Bearer {tok}", "Accept": "text/event-stream"}
    tokens: list[str] = []
    citations: list[dict] = []
    intent = "?"
    ok = False
    with httpx.Client(base_url=BASE, timeout=120) as c:
        with c.stream("POST", f"/api/conversations/{conv}/turns",
                      json={"message": msg}, headers=hdrs) as resp:
            for raw in resp.iter_lines():
                if not raw:
                    continue
                s = raw if isinstance(raw, str) else raw.decode("utf-8", "ignore")
                if not s.startswith("data:"):
                    continue
                payload = s[5:].strip()
                try:
                    evt = json.loads(payload)
                except Exception:
                    continue
                t = evt.get("type") or evt.get("event")
                if t == "token":
                    tokens.append(evt.get("token") or evt.get("delta") or "")
                elif t == "completed":
                    ok = True
                    citations = evt.get("citations") or []
                    am = evt.get("agent_metrics") or {}
                    agents = am.get("agents") or []
                    intent = agents[0] if agents else (evt.get("intent") or "?")
                elif t == "error":
                    print(f"  {label} ERROR: {json.dumps(evt, ensure_ascii=False)[:200]}")
                    return
    full = "".join(tokens)
    flag = ""
    if label == "离题":
        flag = "OK" if (intent == "off_topic" and len(citations) == 0) else "!! 未达预期"
    elif label == "知识题":
        flag = "OK" if (len(citations) <= 2) else f"!! 超过2条引用"
    else:
        flag = "OK" if (len(citations) == 0) else f"!! 泛建议不应有引用({len(citations)})"
    print(f"[{label}] intent={intent}  citations={len(citations)}  {flag}")
    print(f"   回答前80字: {full[:80]!r}")


def main() -> None:
    tok = _token()
    for label, msg in CASES:
        _run(tok, label, msg)


if __name__ == "__main__":
    main()
