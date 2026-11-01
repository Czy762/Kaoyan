"""发一条真实提问走 SSE，验证对话链路恢复（不再 404 model_not_found）。
宿主机跑：py -3.9 scripts/check_sse.py
"""
import json
import httpx

BASE = "http://localhost:8001"
TOKEN_KEY = "D:\\毕业设计\\RAG-kaoyan-starter（re）\\backend\\tests\\phase3\\.loadtest_token"


def _token() -> str:
    with httpx.Client(base_url=BASE, timeout=30) as c:
        r = c.post("/api/auth/login", json={"username": "loadtest_user_01", "password": "LoadTest@01"})
        if r.status_code == 200:
            return r.json()["access_token"]
        r2 = c.post("/api/auth/register", json={"username": "loadtest_user_01", "password": "LoadTest@01", "display_name": "压测用户"})
        if r2.status_code in (200, 201):
            return r2.json()["access_token"]
        raise RuntimeError(f"登录失败 {r.status_code}/{r2.status_code}: {r.text[:100]}")


def main() -> None:
    tok = _token()
    conv = f"conversation-sse-test-{int(__import__('time').time())}"
    hdrs = {"Authorization": f"Bearer {tok}", "Accept": "text/event-stream"}
    with httpx.Client(base_url=BASE, timeout=120) as c:
        with c.stream("POST", f"/api/conversations/{conv}/turns",
                      json={"message": "用一句话介绍考研数学里'导数'的定义"}, headers=hdrs) as resp:
            print(f"SSE HTTP {resp.status_code}")
            status_ok = False
            tokens = []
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
                data = evt.get("data") or {}
                if t == "token":
                    txt = data.get("token") or data.get("delta") or evt.get("token") or ""
                    tokens.append(txt)
                elif t == "completed":
                    status_ok = True
                elif t == "error":
                    print(f"ERROR -> {json.dumps(evt, ensure_ascii=False)[:300]}")
                    break
            full = "".join(tokens)
            print(f"token 数={len(tokens)}  正文前 120 字: {full[:120]!r}")
            print("RESULT:", "OK - 对话链路恢复" if status_ok and full.strip() else ("OK-仅completed无正文" if status_ok else "FAIL"))


if __name__ == "__main__":
    main()
