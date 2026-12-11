"""向量库体检 / 自愈工具（替代 vectorize_all.py 的"全量重灌"）。

为什么需要它
------------
Milvus 的元数据在 etcd，向量数据在 MinIO，本地 WAL 在 milvus_data 卷。
三者只要有一个被清理（`docker compose down -v`、删单个卷）或非优雅关闭，
就会出现「集合不见了」或「集合还在但 load 不出来」——向量没丢，是寻址坏了。
而 MongoDB 的 knowledge_documents 才是事实来源，向量只是派生索引，所以：

    体检（只读）           →  看清楚差在哪
    增量补齐（默认）        →  只补缺失/内容变更的块（通常几秒~几分钟）
    全量重建（--rebuild）   →  极端坏状态（集合永远 load 失败）才用（本机约 25~30 分钟）

用法：
    docker compose exec backend python /app/scripts/vector_store_doctor.py --check
    docker compose exec backend python /app/scripts/vector_store_doctor.py            # 增量补齐
    docker compose exec backend python /app/scripts/vector_store_doctor.py --rebuild  # 删库重建
    docker compose exec backend python /app/scripts/vector_store_doctor.py --warm-cache
    docker compose exec backend python /app/scripts/vector_store_doctor.py --check --limit 50

退出码：--check 时 0=一致，1=需要修复（可直接写进 CI / 定时任务判断）。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("vector_store_doctor")

# 容器内 /app 是 app 包的根（挂载自 backend/app），"/" 进 sys.path 才能 import app.*
for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)


async def _main(args: argparse.Namespace) -> int:
    from app.core.config import settings
    from app.core.mongo_db import get_mongo
    from app.services import vector_store

    db = await get_mongo().__anext__()

    if args.warm_cache:
        print(json.dumps(await vector_store.warm_cache(db), ensure_ascii=False, indent=2))
        return 0

    if args.check:
        report = await vector_store.audit(db)
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        if report["consistent"]:
            logger.info("体检通过：向量库与文档库一致")
            return 0
        logger.warning("体检不一致：缺 %s 块 / 多余 %s 块，执行不带 --check 即可增量补齐",
                       report["missing_chunks"], report["stale_chunks"])
        return 1

    def _progress(done: int, total: int) -> None:
        if total and (done == total or done % 320 == 0):
            logger.info("  embedding %s/%s", done, total)

    if args.rebuild:
        logger.warning("全量重建模式：将删除集合 %s 并按 MongoDB 重新向量化",
                       settings.MILVUS_KNOWLEDGE_COLLECTION)
    try:
        result = await vector_store.heal(
            db, force_rebuild=args.rebuild, prune=not args.no_prune, on_progress=_progress
        )
    except vector_store.VectorHealBusy as exc:
        logger.error("%s（等它跑完即可，别再开第二个任务）", exc)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Milvus 向量库体检与自愈")
    parser.add_argument("--check", action="store_true", help="只体检，不写入（不一致时退出码 1）")
    parser.add_argument("--rebuild", action="store_true", help="删除集合并全量重建（最后手段）")
    parser.add_argument("--no-prune", action="store_true", help="保留多余向量（默认会清理失效块）")
    parser.add_argument("--warm-cache", action="store_true",
                        help="把 Milvus 现成向量抄进本地缓存，之后恢复只需秒级")
    args = parser.parse_args()
    return asyncio.run(_main(args))


if __name__ == "__main__":
    sys.exit(main())
