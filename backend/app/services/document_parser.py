"""完整实现知识库文档导入功能，支持PDF图片提取和原文保留。"""
from __future__ import annotations

import logging
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
import base64

logger = logging.getLogger(__name__)

# 复用 knowledge_service 中的常量，避免重复定义
from .knowledge_service import KNOWLEDGE_COLLECTION  # noqa: E402


class DocumentParser:
    """文档解析器：支持多种格式的文本提取和图片提取。"""

    SUPPORTED_EXTENSIONS = {
        '.pdf': 'pdf',
        '.docx': 'docx',
        '.doc': 'docx',
        '.txt': 'txt',
        '.md': 'md',
        '.markdown': 'md',
    }

    @staticmethod
    async def parse_file(file_path: str | Path) -> dict[str, Any]:
        """解析单个文件，返回文档内容和图片。"""
        path = Path(file_path)
        ext = path.suffix.lower()

        if ext not in DocumentParser.SUPPORTED_EXTENSIONS:
            raise ValueError(f"不支持的文件格式: {ext}")

        parser_name = DocumentParser.SUPPORTED_EXTENSIONS[ext]

        try:
            if parser_name == 'pdf':
                return await DocumentParser._parse_pdf(path)
            elif parser_name in ('docx', 'doc'):
                return await DocumentParser._parse_docx(path)
            elif parser_name in ('txt', 'md'):
                return await DocumentParser._parse_text(path)
            else:
                raise ValueError(f"不支持的解析器: {parser_name}")
        except Exception as e:
            logger.error(f"解析文件失败 {path}: {e}")
            raise

    @staticmethod
    async def _parse_pdf(file_path: Path) -> dict[str, Any]:
        """解析PDF文件，提取文本和图片。"""
        try:
            import fitz  # pymupdf
        except ImportError:
            raise ImportError("请先安装 pymupdf: pip install pymupdf")

        doc = fitz.open(str(file_path))
        try:
            full_text = []
            images = []
            image_counter = 0
            
            for page_num, page in enumerate(doc, 1):
                # 提取文本
                text = page.get_text()
                if text.strip():
                    full_text.append(f"--- 第{page_num}页 ---\n{text}")
                
                # 提取图片
                img_list = page.get_images(full=True)
                for img_index, img in enumerate(img_list, 1):
                    image_counter += 1
                    xref = img[0]
                    base_image = doc.extract_image(xref)
                    image_bytes = base_image["image"]
                    image_ext = base_image["ext"]
                    
                    # 转换为base64
                    image_b64 = base64.b64encode(image_bytes).decode('utf-8')
                    images.append({
                        "index": image_counter,
                        "page": page_num,
                        "format": image_ext,
                        "data": image_b64,
                        "description": f"第{page_num}页图片{img_index}"
                    })
            
            return {
                "content": "\n\n".join(full_text),
                "page_count": len(doc),
                "file_name": file_path.name,
                "images": images,
                "image_count": len(images),
            }
        finally:
            doc.close()

    @staticmethod
    async def _parse_docx(file_path: Path) -> dict[str, Any]:
        """解析Word文档，提取文本和图片。"""
        try:
            from docx import Document
        except ImportError:
            raise ImportError("请先安装 python-docx: pip install python-docx")

        doc = Document(str(file_path))
        full_text = []
        images = []
        image_counter = 0
        
        # 提取段落文本
        for para in doc.paragraphs:
            if para.text.strip():
                full_text.append(para.text)
        
        # 提取图片
        for rel in doc.part.rels.values():
            if "image" in rel.reltype:
                image_counter += 1
                image_part = rel.target_part
                image_bytes = image_part.blob
                image_ext = image_part.content_type.split('/')[-1]
                
                image_b64 = base64.b64encode(image_bytes).decode('utf-8')
                images.append({
                    "index": image_counter,
                    "format": image_ext,
                    "data": image_b64,
                    "description": f"图片{image_counter}"
                })
        
        return {
            "content": "\n\n".join(full_text),
            "page_count": 0,
            "file_name": file_path.name,
            "images": images,
            "image_count": len(images),
        }

    @staticmethod
    async def _parse_text(file_path: Path) -> dict[str, Any]:
        """解析文本文件。"""
        encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    content = f.read()
                return {
                    "content": content,
                    "page_count": 0,
                    "file_name": file_path.name,
                    "images": [],
                    "image_count": 0,
                }
            except UnicodeDecodeError:
                continue
        raise ValueError(f"无法解码文件: {file_path.name}")


class KnowledgeIngestor:
    """知识库入库器：解析文件并导入到MongoDB和Milvus。"""

    def __init__(self, knowledge_service, embedding_client=None):
        self._service = knowledge_service
        self._embedding_client = embedding_client

    async def ingest_file(
        self, file_path: str | Path, category: str = "general",
        display_name: str | None = None, sub_category: str = "",
    ) -> dict:
        """导入单个文件到知识库。display_name：用户原始文件名（去扩展名），避免使用 uuid 重命名后的编号。"""
        path = Path(file_path)

        # 解析文件
        logger.info(f"开始解析文件: {path.name}")
        parsed = await DocumentParser.parse_file(path)
        content = parsed["content"].strip()

        if not content:
            raise ValueError(f"文件内容为空: {path.name}")

        # 生成文档ID
        document_id = f"doc-{uuid.uuid4().hex[:8]}"

        # 指南名称：优先用户原始文件名；无则回退磁盘文件 stem
        guide_name = (display_name or path.stem).strip()

        # 创建文档（包含图片信息）
        doc_data = {
            "document_id": document_id,
            "guide_name": guide_name,
            "category": category,
            "sub_category": sub_category,
            "content": content,
            "page": 0,
            "enabled": True,
            "tags": [],
            "source_file": path.name,
            "file_path": str(path),
            "image_count": parsed.get("image_count", 0),
            "images": parsed.get("images", []),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

        # 保存到MongoDB
        await self._service.create_document(doc_data)
        logger.info(f"文档已保存: {guide_name}, 图片数: {parsed.get('image_count', 0)}")

        # 向量化写入 Milvus（静默降级：失败不影响入库）
        try:
            vectorize = getattr(self._service, "vectorize_document", None)
            if vectorize is not None:
                await self._service.vectorize_document(doc_data, content)
                logger.info(f"文档已向量化: {guide_name}")
        except Exception as vec_err:
            logger.warning(f"向量化失败（不影响入库）: {vec_err}")

        return {
            "document_id": document_id,
            "guide_name": guide_name,
            "category": category,
            "content_length": len(content),
            "source_file": path.name,
            "image_count": parsed.get("image_count", 0),
        }

    async def ingest_directory(self, dir_path: str | Path, category: str = "general") -> dict:
        """批量导入目录下的所有支持格式文件。"""
        path = Path(dir_path)
        if not path.exists():
            raise FileNotFoundError(f"目录不存在: {path}")

        stats = {"total": 0, "success": 0, "failed": 0, "results": []}

        # 支持的文件扩展名
        supported_exts = set(DocumentParser.SUPPORTED_EXTENSIONS.keys())

        # 遍历目录
        for file_path in sorted(path.rglob("*")):
            if file_path.suffix.lower() in supported_exts:
                stats["total"] += 1
                try:
                    result = await self.ingest_file(file_path, category)
                    stats["success"] += 1
                    stats["results"].append({"file": file_path.name, "status": "success", **result})
                    logger.info(f"✓ 导入成功: {file_path.name}")
                except Exception as e:
                    stats["failed"] += 1
                    stats["results"].append({"file": file_path.name, "status": "failed", "error": str(e)})
                    logger.error(f"✗ 导入失败: {file_path.name} - {e}")

        return stats


def create_knowledge_ingestor(knowledge_service, embedding_client=None) -> KnowledgeIngestor:
    """工厂函数：创建知识库入库器。"""
    return KnowledgeIngestor(knowledge_service, embedding_client)
