"""批量向量化脚本：从 MongoDB 遍历 knowledge_documents，对每篇调 vectorize_document 写入 Milvus。

在 backend 容器内执行：
    docker compose exec backend python /app/scripts/vectorize_all.py

或本地（需设好 MONGODB_URI / MILVUS_URI / EMBEDDING_API_BASE）：
    python backend/scripts/vectorize_all.py
"""
import asyncio
import logging
import sys
import time
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
logger = logging.getLogger("vectorize_all")

# 兼容容器（/app 是 backend/app）和本地
for p in ("/", "/app", str(Path(__file__).resolve().parent.parent / "backend")):
    if p not in sys.path:
        sys.path.insert(0, p)

BATCH_SIZE = 20
FLUSH_INTERVAL = 100  # 每 100 篇 flush 一次 Milvus


async def main():
    from app.services.knowledge_service import get_knowledge_service, _milvus_write_sync
    from app.core.config import settings

    svc = get_knowledge_service()

    # 确保 Milvus 连接
    await svc._ensure_milvus()
    if svc._milvus is None:
        logger.error("Milvus 连接失败，无法向量化")
        return 1

    # 连接 Mongo
    if svc._db is None:
        from app.core.mongo_db import get_mongo
        svc._db = await get_mongo().__anext__()
        logger.info(f"MongoDB connected, database={settings.MONGODB_DATABASE}")

    total = await svc._db.knowledge_documents.count_documents({"enabled": True})
    logger.info(f"=== 开始向量化，共 {total} 篇文档 ===")

    success = 0
    failed = 0
    skipped_empty = 0
    t0 = time.perf_counter()

    cursor = svc._db.knowledge_documents.find({"enabled": True})
    idx = 0
    async for doc in cursor:
        idx += 1
        content = (doc.get("content") or "").strip()
        if not content:
            skipped_empty += 1
            continue
        try:
            await svc.vectorize_document(doc, content)
            success += 1
        except Exception as e:
            failed += 1
            logger.warning("向量化失败 %s: %s", doc.get("guide_name", ""), e)

        # 进度日志
        if idx % BATCH_SIZE == 0:
            elapsed = time.perf_counter() - t0
            rate = idx / elapsed if elapsed > 0 else 0
            eta = (total - idx) / rate if rate > 0 else 0
            logger.info(f"[{idx}/{total}] ok={success} fail={failed} skip={skipped_empty} "
                        f"elapsed={elapsed:.0f}s eta={eta:.0f}s")

        # 每 100 篇 flush 一次（确保数据落盘）
        if idx % FLUSH_INTERVAL == 0:
            try:
                from pymilvus import MilvusClient
                mc = MilvusClient(uri=settings.MILVUS_URI, timeout=10)
                mc.flush(settings.MILVUS_KNOWLEDGE_COLLECTION)
                logger.info(f"  → Milvus flush @ {idx}")
            except Exception as e:
                logger.warning(f"  → flush 失败: {e}")

    # 最终 flush
    try:
        from pymilvus import MilvusClient
        mc = MilvusClient(uri=settings.MILVUS_URI, timeout=10)
        mc.flush(settings.MILVUS_KNOWLEDGE_COLLECTION)
        stats = mc.get_collection_stats(settings.MILVUS_KNOWLEDGE_COLLECTION)
        logger.info(f"=== Milvus {settings.MILVUS_KNOWLEDGE_COLLECTION} 统计: {stats} ===")
    except Exception as e:
        logger.warning(f"最终 flush/统计失败: {e}")

    elapsed = time.perf_counter() - t0
    logger.info(f"=== 完成: 成功={success} 失败={failed} 跳过空={skipped_empty} 耗时={elapsed:.0f}s ===")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
