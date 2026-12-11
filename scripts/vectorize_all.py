"""批量向量化（兼容入口，逻辑已统一到 app/services/vector_store.py）。

历史上这个脚本自带一套分块 + 建表 + 写入实现，与入库路径重复，
两边一旦漂移就会出现 chunk_id 对不上、集合 schema 不一致。
现在它只做参数转译，真正的算法复用自愈模块：

    docker compose exec backend python /app/scripts/vectorize_all.py          # 增量补齐（推荐）
    docker compose exec -e FULL=1 backend python /app/scripts/vectorize_all.py # 删集合全量重建

需要只看差多少、不写入时用：scripts/vector_store_doctor.py --check
"""
import asyncio
import json
import logging
import os
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("vectorize_all")

for _p in ("/", "/app"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FULL = os.environ.get("FULL", "0") == "1"


async def main() -> int:
    from app.core.mongo_db import get_mongo
    from app.services import vector_store

    db = await get_mongo().__anext__()

    def _progress(done: int, total: int) -> None:
        if total and (done == total or done % 320 == 0):
            logger.info("  embedding %s/%s", done, total)

    result = await vector_store.heal(db, force_rebuild=FULL, on_progress=_progress)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
