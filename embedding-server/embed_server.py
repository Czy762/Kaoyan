# -*- coding: utf-8 -*-
"""本地 bge-m3 embedding 服务（OpenAI 兼容接口），供 RAG 后端调用。
端口: 9997，接口: POST /v1/embeddings, GET /health
"""
import os
import time
import threading

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "bge-m3")
PORT = int(os.environ.get("EMBED_SERVER_PORT", "9997"))

import torch
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Union, List

torch.set_num_threads(int(os.environ.get("EMBED_THREADS", "8")))

app = FastAPI(title="Local bge-m3 embedding server")

_model = None
_load_lock = threading.Lock()


def get_model():
    global _model
    if _model is None:
        with _load_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                t0 = time.time()
                # 标准加载方式（sentence-transformers 5.x），内部已适配 torch 2.8 / transformers 4.57，
                # 避免旧式 modules=[Transformer, Pooling] 手动组装触发的 meta tensor 兼容 bug
                _model = SentenceTransformer(MODEL_DIR, local_files_only=True)
                print(f"[embed-server] model loaded in {time.time()-t0:.1f}s, dim={_model.get_sentence_embedding_dimension()}", flush=True)
    return _model


class EmbedRequest(BaseModel):
    model: str = "bge-m3"
    input: Union[str, List[str]]


@app.get("/health")
def health():
    return {"status": "ok", "model": "bge-m3", "dim": 1024}


@app.post("/v1/embeddings")
def embeddings(req: EmbedRequest):
    texts = req.input if isinstance(req.input, list) else [req.input]
    texts = [t if isinstance(t, str) else str(t) for t in texts]
    model = get_model()
    vecs = model.encode(texts, normalize_embeddings=True, batch_size=16)
    data = [
        {"object": "embedding", "index": i, "embedding": [float(x) for x in vecs[i]]}
        for i in range(len(texts))
    ]
    return {"object": "list", "data": data, "model": req.model}


if __name__ == "__main__":
    import uvicorn

    print(f"[embed-server] model dir: {MODEL_DIR}", flush=True)
    get_model()  # 启动时预加载，避免首次请求并发构造
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
