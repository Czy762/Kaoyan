# -*- coding: utf-8 -*-
"""Step 4a: 删除旧的 /data/kaoyan/ 前缀文档（Mongo）+ 对应 chunk（Milvus）。
绝不影响 /data/uploads/ 前缀的 832 条文档。
先 dry-run 打印影响面，加 --apply 才真删。
容器内运行:
  docker compose exec -T backend python /app/scripts/revectorize_delete_old.py            # dry-run
  docker compose exec -T backend python /app/scripts/revectorize_delete_old.py --apply    # 执行
"""
import asyncio
import json
import sys

for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

APPLY = "--apply" in sys.argv
MONGO_PREFIX = "^/data/kaoyan/"
DOCID_BATCH = 40  # Milvus 每批 delete 的 docid 数


async def main() -> int:
    from app.core.config import settings
    from app.core.mongo_db import get_mongo

    db = await get_mongo().__anext__()

    # 1. 选出 /data/kaoyan/ 前缀的文档
    cursor = db.knowledge_documents.find(
        {"file_path": {"$regex": MONGO_PREFIX}},
        {"_id": 1, "document_id": 1, "file_path": 1, "category": 1},
    )
    docs = []
    async for d in cursor:
        docs.append(d)
    docids = sorted({d["document_id"] for d in docs if d.get("document_id")})
    by_cat: dict[str, int] = {}
    for d in docs:
        by_cat[d.get("category", "?")] = by_cat.get(d.get("category", "?"), 0) + 1

    print(f"待删 Mongo /data/kaoyan/ 文档: {len(docs)} 条, 分类 {by_cat}")
    print(f"待删 Milvus document_id: {len(docids)} 个")

    # 对照：确认 uploads 前缀数量不受影响
    up_cnt = await db.knowledge_documents.count_documents(
        {"file_path": {"$regex": "^/data/uploads/"}}
    )
    print(f"（对照）/data/uploads/ 文档: {up_cnt} 条 —— 不在本次删除范围")

    if not APPLY:
        print("\n[dry-run] 未删除。加 --apply 执行。")
        return 0

    # 2. 删 Mongo（按 _id，精确）
    ids = [d["_id"] for d in docs]
    res = await db.knowledge_documents.delete_many({"_id": {"$in": ids}})
    print(f"Mongo 已删除: {res.deleted_count} 条")

    # 3. 删 Milvus（按 document_id 分批）
    from pymilvus import MilvusClient
    mc = MilvusClient(uri=settings.MILVUS_URI, timeout=60)
    collection = "knowledge_embeddings"
    before = None
    try:
        before = mc.get_collection_stats(collection).get("row_count")
    except Exception:
        before = "?"
    total_del = 0
    for i in range(0, len(docids), DOCID_BATCH):
        batch = docids[i : i + DOCID_BATCH]
        expr = "document_id in [" + ",".join(json.dumps(x, ensure_ascii=False) for x in batch) + "]"
        r = mc.delete(collection, filter=expr)
        total_del += int(r.get("delete_count", 0)) if isinstance(r, dict) else 0
        print(f"  Milvus 批 {i // DOCID_BATCH + 1}: 删 {total_del} chunks（累计）")
    after = mc.get_collection_stats(collection).get("row_count")
    print(f"Milvus 行数: {before} -> {after}")
    print(f">>> 删除完成: Mongo {res.deleted_count} 条 / Milvus ~{total_del} chunks")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
