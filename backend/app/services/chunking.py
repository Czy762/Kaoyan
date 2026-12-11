"""文档分块：全项目唯一实现。

入库（knowledge_service）、批量重灌（scripts/vectorize_all.py）、
向量库自愈（vector_store）都必须用同一套规则——否则同文档算出的
chunk_id 不一致，会写入重复向量并在检索结果里出现重复段落。

分块策略：按页分隔符切分 → 页内 500 字滑窗（步长 400，重叠 100）
→ 单文档上限 60 块（长文档尾部考点不被截断）。

页码：分隔符 `--- 第N页 ---` 里的 N 会跟随每个块一起返回，
作为检索引用的溯源页码（`page` 字段）。无页标记的文档（批量导入的
考点文本等）页码为 0，前端引用退化为不定位页码。

注意：改动本文件等价于变更向量库内容口径，需全量重灌
（scripts/vector_store_doctor.py --rebuild）。
"""
from __future__ import annotations

import re

# 捕获组是必需的：分块时要拿到页码本身，不只是当分隔符用
PAGE_SEPARATOR = re.compile(r"--- 第(\d+)页 ---")

WINDOW = 500
STEP = 400
MAX_CHUNKS_PER_DOC = 60


def split_content_chunks_with_pages(
    content: str, default_page: int = 0
) -> list[tuple[str, int]]:
    """把文档正文切成 (文本块, 页码) 列表；页码取自页分隔符。"""
    if not content or not content.strip():
        return []

    # re.split 带捕获组：['前置文本', '页号', '该页文本', '页号', '该页文本', ...]
    parts = PAGE_SEPARATOR.split(content)
    segments: list[tuple[str, int]] = [(parts[0], default_page)]
    for i in range(1, len(parts) - 1, 2):
        try:
            page_num = int(parts[i])
        except (TypeError, ValueError):
            page_num = default_page
        segments.append((parts[i + 1], page_num))

    chunks: list[tuple[str, int]] = []
    for part, page_num in segments:
        part = part.strip()
        if not part:
            continue
        if len(part) <= WINDOW:
            chunks.append((part, page_num))
            continue
        offset = 0
        while offset < len(part):
            seg = part[offset:offset + WINDOW].strip()
            if seg:
                chunks.append((seg, page_num))
            if len(part) - offset <= WINDOW:
                break
            offset += STEP

    if not chunks:
        chunks = [(content[:WINDOW].strip(), default_page)]
    return [(text, page) for text, page in chunks[:MAX_CHUNKS_PER_DOC] if text]


def split_content_chunks(content: str, default_page: int = 0) -> list[str]:
    """只取文本块（兼容旧调用点）。页码需要时用 split_content_chunks_with_pages。"""
    return [text for text, _ in split_content_chunks_with_pages(content, default_page)]


def chunk_id_of(document_id: str, index: int) -> str:
    """确定性主键：同一文档同一块序号永远得到同一 ID，重跑天然幂等。"""
    return f"{str(document_id or 'unknown')}-c{index}"
