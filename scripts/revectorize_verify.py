# -*- coding: utf-8 -*-
"""Step 6 验证：文档数 / Milvus 行数 / 分类分布 / content 空值 / 去敏抽查。"""
import asyncio
import sys

for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# 引流/水印残留关键词（ASCII 优先，避免 shell 编码问题）
BAD_TERMS = ["taobao", "tmall", "\u514d\u8d39\u5206\u4eab", "\u4e8c\u7ef4\u7801", "\u516c\u4f17\u53f7"]


async def main() -> int:
    from app.core.config import settings
    from app.core.mongo_db import get_mongo

    db = await get_mongo().__anext__()
    kaoyan_cnt = await db.knowledge_documents.count_documents({"file_path": {"$regex": "^/data/kaoyan/"}})
    uploads_cnt = await db.knowledge_documents.count_documents({"file_path": {"$regex": "^/data/uploads/"}})
    total = await db.knowledge_documents.count_documents({})

    by_cat = await db.knowledge_documents.aggregate([
        {"$match": {"file_path": {"$regex": "^/data/kaoyan/"}}},
        {"$group": {"_id": "$category", "n": {"$sum": 1}}},
        {"$sort": {"n": -1}},
    ]).to_list(20)

    print("=== doc stats ===")
    print("kaoyan docs:", kaoyan_cnt, "(target 140)")
    print("uploads docs:", uploads_cnt, "(should be 832)")
    print("total:", total)
    print("kaoyan by category:")
    for r in by_cat:
        print("   cat=%r n=%d" % (r["_id"], r["n"]))

    from pymilvus import MilvusClient
    mc = MilvusClient(uri=settings.MILVUS_URI, timeout=60)
    stats = mc.get_collection_stats("knowledge_embeddings")
    print("Milvus rows:", stats.get("row_count"))

    empty = await db.knowledge_documents.count_documents({
        "file_path": {"$regex": "^/data/kaoyan/"},
        "$or": [{"content": None}, {"content": ""}],
    })
    print("kaoyan empty-content docs:", empty)

    print("\n=== desensitize spot-check ===")
    samples = [("math", "limit"), ("english", "2019"), ("major", "408-2018")]
    # 实际分类是中文，用 unicode 映射
    cat_map = {"math": "\u6570\u5b66", "english": "\u82f1\u8bed", "major": "\u4e13\u4e1a\u8bfe"}
    for key, feat in samples:
        cat = cat_map[key]
        d = await db.knowledge_documents.find_one(
            {"category": cat, "file_path": {"$regex": feat}},
            {"guide_name": 1, "content": 1, "file_path": 1},
        )
        if not d:
            print("  [%s / %s] not found" % (key, feat))
            continue
        content = d.get("content", "")
        hits = [t for t in BAD_TERMS if t in content.lower()]
        print("  [%s / %s] guide=%r content=%d chars residual=%s"
              % (key, feat, d.get("guide_name"), len(content), hits if hits else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
