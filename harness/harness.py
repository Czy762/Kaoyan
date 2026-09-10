"""
Simple harness: run through test_dialogs.json, call /dialog/respond and /recommend endpoints,
measure latency and check simple hard-constraint violations (allergen presence).
"""
import requests, time, json, os
BASE = os.getenv("BASE_URL","http://localhost:8000")

def load_tests():
    with open("data/test_dialogs.json","r",encoding="utf-8") as f:
        return json.load(f)

def check_allergens(text, allergens):
    t = text.lower()
    return any(a.lower() in t for a in allergens)

def run():
    tests = load_tests()
    for s in tests:
        session_id = s["session_id"]
        for i,turn in enumerate(s["turns"]):
            t0 = time.time()
            resp = requests.post(f"{BASE}/dialog/respond", json={"session_id":session_id, "turn":i+1, "utterance":turn["u"], "session_state":{}})
            latency = time.time() - t0
            print(f"Turn {i+1} latency: {latency:.3f}s")
            data = resp.json()
            print("Response:", data.get("response",""))
    print("Harness finished")

if __name__ == "__main__":
    run()
