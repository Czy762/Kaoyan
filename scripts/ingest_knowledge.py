#!/usr/bin/env python3
"""卫健委营养指南 PDF 知识库入库脚本（简化版）"""
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 设置指南目录
os.environ['GUIDE_DIR_PATH'] = '/tmp/guides'

# 添加项目路径
sys.path.insert(0, '/app')
sys.path.insert(0, '/app/app')


async def main():
    """执行 PDF 知识库入库"""
    try:
        from services.knowledge_ingestor import KnowledgeIngestor, GUIDE_DIR
        from core.config import settings
        from pymilvus import MilvusClient
        from openai import AsyncOpenAI
        
        logger.info(f"📚 指南目录: {GUIDE_DIR}")
        logger.info(f"📚 目录存在: {GUIDE_DIR.exists()}")
        
        if not GUIDE_DIR.exists():
            logger.error("❌ 指南目录不存在")
            return 1
        
        pdf_files = sorted(GUIDE_DIR.rglob("*.pdf"))
        if not pdf_files:
            logger.error("❌ 未找到 PDF 文件")
            return 1
        
        logger.info(f"📚 发现 {len(pdf_files)} 个 PDF 文件")
        for f in pdf_files:
            logger.info(f"  - {f.name}")
        
        # 检查 Milvus 连接
        logger.info(f"🔌 连接 Milvus: {settings.MILVUS_URI}")
        try:
            milvus_client = MilvusClient(uri=settings.MILVUS_URI)
            collections = milvus_client.list_collections()
            logger.info(f"✅ Milvus 连接成功，现有 collections: {collections}")
        except Exception as e:
            logger.warning(f"⚠️ Milvus 连接失败: {e}")
            logger.warning("提示：请先启动 Milvus 服务或跳过向量入库")
            return 1
        
        # 检查嵌入 API
        logger.info(f"🔌 检查嵌入 API...")
        api_key = settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY
        api_base = settings.EMBEDDING_API_BASE or settings.LLM_API_BASE
        model = settings.EMBEDDING_MODEL or settings.EMBED_MODEL_NAME
        
        if not api_key:
            logger.warning("⚠️ 未配置 API Key，将跳过向量化步骤")
            logger.warning("提示：请在 .env 文件中配置 EMBEDDING_API_KEY")
            logger.info("\n📋 如需入库，请执行以下步骤：")
            logger.info("  1. 在 docker-compose.yml 中添加 EMBEDDING_API_KEY 环境变量")
            logger.info("  2. 或使用本地嵌入模型")
            return 0
        
        logger.info(f"✅ API 配置: {api_base}")
        
        # 创建入库器
        client = AsyncOpenAI(api_key=api_key, base_url=api_base)
        ingestor = KnowledgeIngestor(
            milvus_client=milvus_client,
            embedding_client=client,
            collection_name=settings.MILVUS_KNOWLEDGE_COLLECTION,
        )
        
        # 执行入库
        logger.info(f"\n🚀 开始入库...")
        stats = await ingestor.ingest_all()
        
        logger.info(f"\n✅ 入库完成！")
        logger.info(f"  总文件数: {stats['total']}")
        logger.info(f"  成功: {stats['success']}")
        logger.info(f"  失败: {stats['failed']}")
        logger.info(f"  知识片段: {stats['chunks']}")
        
        return 0 if stats['failed'] == 0 else 1
        
    except ImportError as e:
        logger.error(f"❌ 导入失败: {e}")
        logger.error("提示：请安装依赖: pip install pymupdf pymilvus openai")
        return 1
    except Exception as e:
        logger.error(f"❌ 入库失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
