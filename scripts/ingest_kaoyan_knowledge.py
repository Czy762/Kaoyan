#!/usr/bin/env python3
"""考研知识库批量入库脚本（阶段 1：数据层）。

数据目录约定（默认 data/kaoyan/）：
    data/kaoyan/<科目>/<资料文件>
      科目目录名会被自动归一化为知识库分类：
        考研政治 / 思想政治 / 思修       -> 政治
        考研英语 / 英语                  -> 英语
        考研数学 / 高数 / 线性代数 / 概率 -> 数学
        408 / 计算机 / 专业课            -> 专业课
        其它目录名                       -> 直接作为分类名
      支持格式：.pdf .docx .doc .txt .md .markdown

在 Docker 环境中执行（推荐）：
    docker compose exec backend python /app/scripts/ingest_kaoyan_knowledge.py

本地开发环境执行（需先启动 MongoDB / Milvus，并配置 backend/.env）：
    python scripts/ingest_kaoyan_knowledge.py

可通过环境变量覆盖数据目录：
    KAOYAN_DATA_DIR=D:/我的资料 python scripts/ingest_kaoyan_knowledge.py

导入结果：文档写入 MongoDB（knowledge_documents），向量写入 Milvus（knowledge_embeddings）。
同文件重复执行会自动跳过（按 file_path 去重）。
"""
import asyncio
import logging
import os
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# 兼容两种运行路径：
#  - 容器：/app 为 backend/app 挂载点，包名是根目录下的 app（import app 需要 "/" 在 sys.path）
#  - 本地：backend/app 与 backend 加入 sys.path
_APP_DIR = Path(__file__).resolve().parent.parent / "backend" / "app"
for _p in ("/", "/app", str(_APP_DIR), str(_APP_DIR.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# 科目目录名 -> 知识库分类 归一化映射
_SUBJECT_ALIASES: dict[str, str] = {
    "政治": "政治", "考研政治": "政治", "思想政治": "政治", "思修": "政治", "政治理论": "政治",
    "英语": "英语", "考研英语": "英语",
    "数学": "数学", "考研数学": "数学", "高数": "数学", "高等数学": "数学",
    "线性代数": "数学", "线代": "数学", "概率论": "数学", "概率": "数学",
    "专业课": "专业课", "408": "专业课", "计算机": "专业课",
}
DEFAULT_CATEGORY = "专业课"
SUPPORTED_EXTS = {".pdf", ".docx", ".doc", ".txt", ".md", ".markdown"}
DEFAULT_DATA_DIR = "/data/kaoyan"


def normalize_category(folder_name: str) -> str:
    """目录名归一化为知识库分类名。"""
    name = (folder_name or "").strip()
    if not name:
        return DEFAULT_CATEGORY
    return _SUBJECT_ALIASES.get(name, name)


def collect_files(data_root: Path) -> list[tuple[Path, str]]:
    """扫描数据目录，返回 (文件路径, 分类) 列表。分类取文件相对根目录的第一级目录名。"""
    files: list[tuple[Path, str]] = []
    if not data_root.exists():
        logger.warning(f"数据目录不存在: {data_root}")
        return files
    for file_path in sorted(data_root.rglob("*")):
        if file_path.suffix.lower() not in SUPPORTED_EXTS:
            continue
        try:
            rel = file_path.relative_to(data_root)
        except ValueError:
            continue
        parts = rel.parts
        folder = parts[0] if len(parts) > 1 else ""
        files.append((file_path, normalize_category(folder)))
    return files


async def main() -> int:
    data_root = Path(os.environ.get("KAOYAN_DATA_DIR", DEFAULT_DATA_DIR))
    logger.info(f"📚 数据目录: {data_root}")

    files = collect_files(data_root)
    if not files:
        logger.error("❌ 未找到可导入的资料文件（支持 .pdf/.docx/.doc/.txt/.md/.markdown）")
        return 1

    logger.info(f"📚 发现 {len(files)} 个文件")
    for f, cat in files:
        logger.info(f"  [{cat}] {f.name}")

    try:
        from services.document_parser import KnowledgeIngestor
        from services.knowledge_service import get_knowledge_service
    except ImportError as e:
        logger.error(f"❌ 导入依赖失败: {e}（请确认在 backend 容器内运行，或已安装 backend/app/requirements.txt）")
        return 1

    service = get_knowledge_service()
    ingestor = KnowledgeIngestor(service)

    stats = {"total": 0, "success": 0, "failed": 0, "skipped": 0}
    for file_path, category in files:
        stats["total"] += 1
        try:
            # 去重：同一 file_path 已入库则跳过
            exists = None
            if service._db is not None:
                exists = await service._db.knowledge_documents.find_one({"file_path": str(file_path)})
            if exists:
                logger.info(f"⏭ 已存在，跳过: {file_path.name} [{category}]")
                stats["skipped"] += 1
                continue
            result = await ingestor.ingest_file(file_path, category, display_name=file_path.stem)
            stats["success"] += 1
            logger.info(f"✓ {file_path.name} [{category}] -> {result['content_length']} 字符")
        except Exception as e:
            stats["failed"] += 1
            logger.error(f"✗ {file_path.name} 导入失败: {e}")

    logger.info(
        f"\n✅ 导入完成: 总数 {stats['total']}, 成功 {stats['success']}, "
        f"跳过 {stats['skipped']}, 失败 {stats['failed']}"
    )
    return 0 if stats["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
