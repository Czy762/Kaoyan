# -*- coding: utf-8 -*-
"""查 ingest 进度：/data/kaoyan/ 前缀当前多少条。"""
import asyncio, sys
for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

async def main():
    from app.core.mongo_db import get_mongo
    db = await get_mongo().__anext__()
    c = await db.knowledge_documents.count_documents({"file_path": {"$regex": "^/data/kaoyan/"}})
    print("/data/kaoyan/ 当前文档数:", c, "（目标 140）")
    up = await db.knowledge_documents.count_documents({"file_path": {"$regex": "^/data/uploads/"}})
    print("/data/uploads/ 文档数:", up, "（应保持 832）")
    total = await db.knowledge_documents.count_documents({})
    print("knowledge_documents 总条数:", total)

if __name__ == "__main__":
    asyncio.run(main())
