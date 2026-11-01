"""检查知识库导入进度（宿主机容器内跑）。"""
import sys
sys.path.insert(0, "/")
import asyncio
from collections import Counter

async def main():
    from app.core.mongo_db import get_mongo
    db = await get_mongo().__anext__()
    total = await db.knowledge_documents.count_documents({})
    uv = await db.knowledge_documents.count_documents({"user_visible": True})
    c = Counter()
    async for d in db.knowledge_documents.find({}, {"category": 1, "user_visible": 1}):
        c[(d.get("category"), bool(d.get("user_visible", True)))] += 1
    print(f"TOTAL={total} USER_VISIBLE={uv}")
    for k, v in sorted(c.items(), key=lambda x: (-x[1], str(x[0]))):
        print(f"  {k[0]}: visible={v}" if k[1] else f"  {k[0]}: hidden={v}")
    # 看是否有新增文档（guide_name 含 真题/讲义 等补充数据特征）
    kw = {"$regex": "(真题|高数|导数|行列式|微分方程|考研)"}
    n = await db.knowledge_documents.count_documents({"guide_name": kw})
    print(f"guide_name 命中补充特征: {n}")

asyncio.run(main())
