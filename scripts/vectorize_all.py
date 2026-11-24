"""批量向量化（优化版）：批量调用 embedding 服务 + 批量写入 Milvus，比逐篇快 10-20 倍。

用法（容器内）：
    # 全量 814 篇（预计 5-10 分钟）
    docker compose exec backend python /app/scripts/vectorize_all.py
    # 冒烟 1 篇
    docker compose exec -e LIMIT=1 backend python /app/scripts/vectorize_all.py
    # 仅补充无向量文档
    docker compose exec -e ONLY_MISSING=1 backend python /app/scripts/vectorize_all.py
"""
import asyncio
import hashlib
import logging
import os
import sys
import time
import uuid

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("vectorize_all")

for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

BATCH_SIZE = 16       # embedding 每批文本数（本地 bge-m3 支持 batch_size=16）
MILVUS_INSERT_BATCH = 500  # Milvus 每批 insert 行数
LIMIT = int(os.environ.get("LIMIT", "0") or 0)
ONLY_MISSING = os.environ.get("ONLY_MISSING", "0") == "1"
COLLECTION = "knowledge_embeddings"


def _chunks_of(content: str) -> list[str]:
    """与 knowledge_service.vectorize_document 完全一致的分块策略：
    按页切分 → 页内 500 字滑窗（步长 400，overlap 100）→ 上限 60 块。"""
    import re
    page_parts = re.split(r"--- 第\d+页 ---", content)
    chunks: list[str] = []
    window, step = 500, 400
    for part in page_parts:
        part = part.strip()
        if not part:
            continue
        if len(part) <= window:
            chunks.append(part)
        else:
            i = 0
            while i < len(part):
                seg = part[i:i + window].strip()
                if seg:
                    chunks.append(seg)
                if len(part) - i <= window:
                    break
                i += step
    if not chunks:
        chunks = [content[:500].strip()]
    return chunks[:60]


async def main() -> int:
    from app.core.config import settings
    from app.core.mongo_db import get_mongo

    # --- 连接 Mongo ---
    db = await get_mongo().__anext__()
    filter_doc = {"enabled": True}
    total = await db.knowledge_documents.count_documents(filter_doc)
    limit_desc = f"（LIMIT={LIMIT}）" if LIMIT else ""
    logger.info(f"=== 开始批量向量化，{total} 篇{limit_desc}{'（仅缺向量的）' if ONLY_MISSING else ''} ===")

    # --- 连接 Milvus ---
    from pymilvus import MilvusClient, CollectionSchema, FieldSchema, DataType, utility
    from pymilvus.milvus_client.index import IndexParams

    mc = MilvusClient(uri=settings.MILVUS_URI, timeout=30)
    if not mc.has_collection(COLLECTION):
        fields = [
            FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, max_length=64, is_primary=True),
            FieldSchema(name="document_id", dtype=DataType.VARCHAR, max_length=128),
            FieldSchema(name="dense_vector", dtype=DataType.FLOAT_VECTOR, dim=1024),
            FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=4000),
            FieldSchema(name="page", dtype=DataType.INT64),
            FieldSchema(name="guide_name", dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=128),
            FieldSchema(name="owner_id", dtype=DataType.VARCHAR, max_length=64),
            FieldSchema(name="enabled", dtype=DataType.BOOL),
        ]
        schema = CollectionSchema(fields=fields, description="知识库向量集合")
        mc.create_collection(COLLECTION, schema=schema)
        ip = IndexParams()
        ip.add_index(field_name="dense_vector", index_type="FLAT", metric_type="COSINE")
        mc.create_index(COLLECTION, ip)
        logger.info(f"Milvus collection {COLLECTION} 已创建")
    if not mc.get_load_state(COLLECTION):
        mc.load_collection(COLLECTION)
        logger.info(f"Milvus collection {COLLECTION} 已加载")

    # --- 检查已有哪些 document_id 已有向量（ONLY_MISSING 模式跳过已有）---
    existing_doc_ids: set[str] = set()
    if ONLY_MISSING:
        existing_doc_ids = set()
        # 查询已有向量（最多 10000 条）
        try:
            rows = mc.query(COLLECTION, filter="", output_fields=["document_id"], limit=10000)
            existing_doc_ids = {r["document_id"] for r in rows}
            logger.info(f"已发现 {len(existing_doc_ids)} 个文档已有向量，将跳过")
        except Exception:
            pass

    # --- 批量收集所有 chunk ---
    from openai import AsyncOpenAI
    emb_client = AsyncOpenAI(
        api_key=settings.EMBEDDING_API_KEY or "any",
        base_url=settings.EMBEDDING_API_BASE,
    )

    all_jobs: list[dict] = []  # {doc, chunk, chunk_idx}
    cursor = db.knowledge_documents.find(filter_doc)
    if LIMIT:
        cursor = cursor.limit(LIMIT)

    docs_scanned = 0
    docs_skipped = 0
    async for doc in cursor:
        content = (doc.get("content") or "").strip()
        if not content:
            docs_skipped += 1
            continue
        if ONLY_MISSING and doc.get("document_id", "") in existing_doc_ids:
            docs_skipped += 1
            continue
        chunks = _chunks_of(content)
        for ci, chunk in enumerate(chunks):
            all_jobs.append({
                "doc": doc,
                "chunk": chunk,
                "chunk_idx": ci,
            })
        docs_scanned += 1

    total_chunks = len(all_jobs)
    logger.info(f"扫描 {docs_scanned} 篇（跳过 {docs_skipped}），共 {total_chunks} 个 chunk 待向量化")

    if total_chunks == 0:
        logger.info("无需向量化，完成")
        return 0

    # --- 批量 embedding ---
    t0 = time.perf_counter()
    vectors: list[list[float]] = []
    embed_errors = 0
    for i in range(0, total_chunks, BATCH_SIZE):
        batch = all_jobs[i:i + BATCH_SIZE]
        texts = [j["chunk"] for j in batch]
        try:
            resp = await asyncio.wait_for(
                emb_client.embeddings.create(model=settings.EMBEDDING_MODEL or "bge-m3", input=texts),
                timeout=30,
            )
            batch_vecs = [[float(x) for x in item.embedding] for item in resp.data]
            vectors.extend(batch_vecs)
        except Exception as e:
            embed_errors += len(batch)
            logger.warning(f"embedding 批次 {i//BATCH_SIZE} 失败 ({len(batch)} 条): {e}")
            vectors.extend([] for _ in batch)  # 占位，保持 index 对齐
        if i % (BATCH_SIZE * 10) == 0 and i > 0:
            elapsed = time.perf_counter() - t0
            progress = min(i + BATCH_SIZE, total_chunks)
            rate = progress / elapsed if elapsed > 0 else 0
            eta = (total_chunks - progress) / rate if rate > 0 else 0
            logger.info(f"  embedding {progress}/{total_chunks} ({elapsed:.0f}s, eta={eta:.0f}s)")

    logger.info(f"embedding 完成: {total_chunks - embed_errors}/{total_chunks} 成功, {embed_errors} 失败, "
                f"耗时 {time.perf_counter()-t0:.0f}s")

    # --- 批量写入 Milvus ---
    t1 = time.perf_counter()
    # 对齐：vectors 中每条对应 all_jobs 同下标；失败批次占位为空列表，跳过
    valid_jobs: list[tuple[dict, list[float]]] = []
    for global_idx in range(total_chunks):
        if vectors[global_idx]:
            valid_jobs.append((all_jobs[global_idx], vectors[global_idx]))

    inserted = 0
    for i in range(0, len(valid_jobs), MILVUS_INSERT_BATCH):
        batch = valid_jobs[i:i + MILVUS_INSERT_BATCH]
        data = []
        for job, vec in batch:
            doc = job["doc"]
            chunk_text = job["chunk"]
            # 确定性 chunk_id（与 knowledge_service 一致）：重跑幂等
            doc_id = str(doc.get("document_id", "") or "unknown")
            data.append({
                "chunk_id": f"{doc_id}-c{job['chunk_idx']}",
                "document_id": doc_id,
                "dense_vector": vec,
                "content": chunk_text[:4000],
                "page": doc.get("page", 0),
                "guide_name": (doc.get("guide_name", "") or "")[:512],
                "category": (doc.get("category", "") or "")[:128],
                "owner_id": str(doc.get("owner_id", "") or "public")[:64],
                "enabled": True,
            })
        try:
            mc.upsert(collection_name=COLLECTION, data=data)
            inserted += len(data)
        except Exception as e:
            logger.warning(f"Milvus upsert batch @ {i} 失败: {e}")

    mc.flush(COLLECTION)
    stats = mc.get_collection_stats(COLLECTION)
    logger.info(f"=== Milvus {COLLECTION}: {stats} ===")
    logger.info(f"=== 完成: 扫描 {docs_scanned} 篇, 向量化 {inserted} chunks, "
                f"失败 {embed_errors} 条, 总耗时 {time.perf_counter()-t0:.0f}s ===")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
