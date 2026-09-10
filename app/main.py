from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
import os
from app.pipeline import RAGPipeline
from dotenv import load_dotenv
import time
from optimizer.optimizer import make_menu_for_group
import redis

load_dotenv()

app = FastAPI(title="ZX-2026-0301 Starter RAG (Milvus+Redis)")

# instantiate pipeline
pipeline = RAGPipeline()

# redis client for session/high-concurrency caching
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

class Profile(BaseModel):
    id: str
    age: int
    sex: str
    height_cm: float = None
    weight_kg: float = None
    bmi: float = None
    indicators: Dict[str, Any] = {}
    chronic: List[str] = []
    allergens: List[str] = []
    preferences: Dict[str, Any] = {}

class SingleRequest(BaseModel):
    profile: Profile
    meal_type: str = "lunch"

class MultiRequest(BaseModel):
    profiles: List[Profile]
    constraints: Dict[str, Any] = {}

class DialogRequest(BaseModel):
    session_id: str
    turn: int
    utterance: str
    session_state: Dict[str, Any] = {}

@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/recommend/single_meal")
def recommend_single(req: SingleRequest):
    start = time.time()
    query = f"Recommend a {req.meal_type} for a {req.profile.age}-year-old with conditions {req.profile.chronic} and preferences {req.profile.preferences}."
    docs = pipeline.retrieve(query, filters=None, top_k=50)
    # post-filter hard constraints (allergens)
    filtered = []
    for d in docs:
        ingredients = d.meta.get("ingredients", "")
        if any(a.lower() in str(ingredients).lower() for a in req.profile.allergens or []):
            continue
        filtered.append(d)
    if not filtered:
        raise HTTPException(status_code=422, detail="No dishes match hard constraints")
    prompt = f"Please recommend one dish (name + short reason) appropriate for the profile. Hard constraints must not be violated."
    gen = pipeline.generate(prompt, filtered[:10])
    end = time.time()
    return {"recommendation": gen, "evidence_ids": [d.id for d in filtered[:5]], "latency_s": end-start}

@app.post("/recommend/multi_person_menu")
def recommend_multi(req: MultiRequest):
    start = time.time()
    combined_allergens = set()
    for p in req.profiles:
        combined_allergens |= set([a.lower() for a in p.allergens or []])
    q = "Menu items (main/side/soup) for mixed group"
    docs = pipeline.retrieve(q, top_k=200)
    candidates = []
    for d in docs:
        ingr = d.meta.get("ingredients", "")
        if any(a in str(ingr).lower() for a in combined_allergens):
            continue
        candidates.append({
            "id": d.id,
            "name": d.meta.get("name"),
            "meta": d.meta
        })
    menu = make_menu_for_group(candidates, req.profiles, req.constraints)
    end = time.time()
    return {"menu": menu, "evidence_count": len(candidates), "latency_s": end-start}

@app.post("/dialog/respond")
def dialog(req: DialogRequest):
    start = time.time()
    # manage session state in redis (simple example)
    key = f"session:{req.session_id}"
    if req.session_state:
        # merge with existing
        redis_client.hset(key, mapping={"last_turn": req.turn, "last_utterance": req.utterance})
    docs = pipeline.retrieve(req.utterance, top_k=10)
    gen = pipeline.generate(req.utterance, docs)
    end = time.time()
    return {"response": gen, "evidence_ids": [d.id for d in docs], "latency_s": end-start}
