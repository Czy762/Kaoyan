"""卫健委营养指南 PDF 知识库入库服务。

将 `卫健委发布的营养指南/` 目录下的 PDF 文档解析、切片、向量化并入库 Milvus。
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

# 指南目录：优先使用环境变量，否则使用默认路径
_GUIDE_DIR_ENV = os.environ.get('GUIDE_DIR_PATH', None)
if _GUIDE_DIR_ENV:
    GUIDE_DIR = Path(_GUIDE_DIR_ENV)
else:
    _PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
    GUIDE_DIR = _PROJECT_ROOT / "卫健委发布的营养指南"


class KnowledgeChunk:
    """知识片段数据模型。"""
    __slots__ = ("chunk_id", "guide_name", "category", "content", "page", "vector")

    def __init__(
        self,
        chunk_id: str,
        guide_name: str,
        category: str,
        content: str,
        page: int,
        vector: list[float],
    ) -> None:
        self.chunk_id = chunk_id
        self.guide_name = guide_name
        self.category = category
        self.content = content
        self.page = page
        self.vector = vector


class KnowledgeIngestor:
    """解析 PDF 指南文档，切片并向量化入库 Milvus。"""

    def __init__(
        self,
        milvus_client: Any,
        embedding_client: Any,
        collection_name: str = "knowledge_embeddings",
        chunk_size: int = 300,
        chunk_overlap: int = 50,
    ) -> None:
        self._milvus = milvus_client
        self._embed = embedding_client
        self._collection = collection_name
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

    async def ingest_all(self) -> dict:
        """扫描指南目录，解析所有 PDF，入库。"""
        stats = {"total": 0, "success": 0, "failed": 0, "chunks": 0}
        if not GUIDE_DIR.exists():
            logger.warning(f"指南目录不存在: {GUIDE_DIR}")
            return stats

        pdf_files = sorted(GUIDE_DIR.rglob("*.pdf"))
        if not pdf_files:
            logger.warning(f"指南目录中未找到 PDF 文件: {GUIDE_DIR}")
            return stats

        logger.info(f"发现 {len(pdf_files)} 个 PDF 文件，开始入库...")

        for pdf_path in pdf_files:
            stats["total"] += 1
            try:
                chunks = await self._parse_pdf(pdf_path)
                if chunks:
                    await self._upsert_chunks(chunks)
                    stats["success"] += 1
                    stats["chunks"] += len(chunks)
                    logger.info(f"✓ {pdf_path.name}: {len(chunks)} 个片段")
                else:
                    logger.warning(f"⚠ {pdf_path.name}: 未提取到有效内容")
            except Exception as e:
                stats["failed"] += 1
                logger.error(f"✗ {pdf_path.name} 入库失败: {e}", exc_info=True)

        logger.info(f"入库完成: 总计 {stats['total']} 文件, 成功 {stats['success']}, 失败 {stats['failed']}, 共 {stats['chunks']} 个知识片段")
        return stats

    async def _parse_pdf(self, pdf_path: Path) -> list[KnowledgeChunk]:
        """解析单个 PDF，按段落切片，向量化。"""
        try:
            import fitz  # pymupdf
        except ImportError:
            logger.error(f"pymupdf 未安装，无法解析 PDF: {pdf_path.name}")
            return []

        doc = fitz.open(pdf_path)
        try:
            guide_name = self._extract_guide_name(pdf_path)
            disease_category = self._extract_disease_category(pdf_path)

            chunks: list[KnowledgeChunk] = []
            for page_num, page in enumerate(doc, 1):
                text = page.get_text()
                if not text.strip():
                    continue
                paragraphs = self._split_paragraphs(text)
                for para in paragraphs:
                    if len(para.strip()) < 30:
                        continue
                    vector = await self._embed_text(para)
                    chunk_id = self._make_chunk_id(guide_name, page_num, para)
                    chunks.append(KnowledgeChunk(
                        chunk_id=chunk_id,
                        guide_name=guide_name,
                        category=disease_category,
                        content=para.strip(),
                        page=page_num,
                        vector=vector,
                    ))
            return chunks
        finally:
            doc.close()

    @staticmethod
    def _extract_guide_name(pdf_path: Path) -> str:
        """从文件名提取指南名称。"""
        name = pdf_path.stem
        # 去除版本号后缀
        name = re.sub(r"（\d{4}年版）", "", name)
        return name

    @staticmethod
    def _extract_disease_category(pdf_path: Path) -> str:
        """从目录结构推断病种分类。"""
        parent_name = pdf_path.parent.name
        # 清理目录名
        category = re.sub(r"（\d{4}年版）", "", parent_name)
        category = category.replace("食养指南", "").replace("诊疗方案", "").strip()
        return category or "其他"

    @staticmethod
    def _split_paragraphs(text: str) -> list[str]:
        """按空行分割段落，保留非空段落。"""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        # 进一步分割超长段落
        result = []
        for para in paragraphs:
            if len(para) <= 400:
                result.append(para)
            else:
                # 按句号分割长段落
                sentences = re.split(r"(?<=[。！？])", para)
                current = ""
                for s in sentences:
                    current += s
                    if len(current) >= 200:
                        result.append(current.strip())
                        current = ""
                if current.strip():
                    result.append(current.strip())
        return result

    async def _embed_text(self, text: str) -> list[float]:
        """向量化文本。"""
        try:
            result = self._embed.embed(text)
            if asyncio.iscoroutine(result):
                result = await result
            return [float(v) for v in result]
        except Exception as e:
            logger.warning(f"向量化失败: {e}")
            return [0.0] * 768  # 默认维度

    @staticmethod
    def _make_chunk_id(guide_name: str, page: int, content: str) -> str:
        """生成唯一 chunk ID。"""
        hash_input = f"{guide_name}:{page}:{content[:100]}"
        return hashlib.sha256(hash_input.encode()).hexdigest()[:16]

    async def _upsert_chunks(self, chunks: list[KnowledgeChunk]) -> None:
        """批量 upsert 到 Milvus。"""
        if not chunks:
            return

        data = [
            {
                "id": chunk.chunk_id,
                "guide_name": chunk.guide_name,
                "category": chunk.category,
                "content": chunk.content,
                "page": chunk.page,
                "vector": chunk.vector,
            }
            for chunk in chunks
        ]

        try:
            await asyncio.to_thread(
                self._milvus.upsert,
                collection_name=self._collection,
                data=data,
            )
        except Exception as e:
            logger.error(f"Milvus upsert 失败: {e}")
            raise

    async def search(self, query: str, top_k: int = 5) -> list[dict]:
        """检索相关知识片段。"""
        try:
            vector = await self._embed_text(query)
        except Exception as e:
            logger.warning(f"检索向量化失败: {e}")
            return []

        try:
            results = await asyncio.to_thread(
                self._milvus.search,
                collection_name=self._collection,
                data=[vector],
                anns_field="vector",
                limit=top_k,
                output_fields=["guide_name", "category", "content", "page"],
            )
            if not results:
                return []
            hits = results[0] if results else []
            return [
                {
                    "guide_name": hit.get("entity", {}).get("guide_name", ""),
                    "category": hit.get("entity", {}).get("category", ""),
                    "content": hit.get("entity", {}).get("content", ""),
                    "page": hit.get("entity", {}).get("page", 0),
                    "score": hit.get("distance", hit.get("score", 0)),
                }
                for hit in hits
            ]
        except Exception as e:
            logger.error(f"Milvus 检索失败: {e}")
            return []


def create_knowledge_ingestor(milvus_client: Any, embedding_client: Any) -> KnowledgeIngestor:
    """工厂函数：创建知识库入库器。"""
    return KnowledgeIngestor(
        milvus_client=milvus_client,
        embedding_client=embedding_client,
    )
