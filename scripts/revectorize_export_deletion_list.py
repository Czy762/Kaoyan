# -*- coding: utf-8 -*-
"""Step 1b: 导出 /data/kaoyan/ 前缀文档的 Mongo _id + Milvus document_id 清单（回滚材料）。
只读，不删除任何数据。
容器内运行: docker compose exec -T backend python /app/scripts/revectorize_export_deletion_list.py
"""
import asyncio
import json
import sys

for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

OUT_DIR = "/tmp/revectorize"


async def main() -> int:
    from app.core.config import settings
    from app.core.mongo_db import get_mongo

    db = await get_mongo().__anext__()
    prefix = "/data/kaoyan/"

    # file_path 形如 /data/kaoyan/数学/xxx.pdf —— 直接用字面前缀匹配（/ 无需转义）
    cursor = db.knowledge_documents.find(
        {"file_path": {"$regex": "^/data/kaoyan/"}},
        {"_id": 1, "document_id": 1, "file_path": 1, "category": 1},
    )
    docs = []
    async for d in cursor:
        docs.append({
            "mongo_id": str(d["_id"]),
            "document_id": d.get("document_id", ""),
            "file_path": d.get("file_path", ""),
            "category": d.get("category", ""),
        })

    by_cat: dict[str, int] = {}
    for d in docs:
        by_cat[d["category"]] = by_cat.get(d["category"], 0) + 1

    import os
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(f"{OUT_DIR}/old_mongo_docs.jsonl", "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(f"{OUT_DIR}/old_milvus_docids.json", "w", encoding="utf-8") as f:
        json.dump(sorted({d["document_id"] for d in docs if d["document_id"]}), f, ensure_ascii=False, indent=2)

    print(f"Mongo /data/kaoyan/ 前缀文档: {len(docs)} 条, 分类分布: {by_cat}")

    # Milvus 侧行数核对（不删除）
    try:
        from pymilvus import MilvusClient
        mc = MilvusClient(uri=settings.MILVUS_URI, timeout=30)
        stats = mc.get_collection_stats("knowledge_embeddings")
        print("Milvus knowledge_embeddings 总行数:", stats.get("row_count", stats))
    except Exception as e:
        print("Milvus 统计获取失败:", e)

    print(f">>> 清单已写入 {OUT_DIR}/old_mongo_docs.jsonl + old_milvus_docids.json")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
