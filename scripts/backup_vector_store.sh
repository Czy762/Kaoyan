#!/usr/bin/env bash
# Milvus 元数据备份脚本：etcd snapshot（小而关键，集合定义全在里面）
#
# 背景：2026-11-23 集合元数据丢失（etcd revision 压缩 + 非优雅关机），
# 向量数据虽在 MinIO 完好但无法寻址，只能重灌。此脚本用于防止再次发生。
#
# 用法（在项目根目录执行）：
#   bash scripts/backup_vector_store.sh          # 只备份 etcd 元数据（几 MB，日常用）
#   bash scripts/backup_vector_store.sh --full   # 额外打包 MinIO 向量数据（约 800MB）
#
# 恢复方法（元数据丢失时）：
#   docker compose stop milvus-standalone
#   docker cp backups/vector-store/etcd-snap-<date>.db kaoyan-etcd:/tmp/snap.db
#   docker exec kaoyan-etcd etcdctl snapshot restore /tmp/snap.db --data-dir=/etcd
#   docker compose restart etcd milvus-standalone
#   # 若快照也没有，则用 scripts/vectorize_all.py 从 Mongo 重灌（5-10 分钟）
set -euo pipefail

DATE=$(date +%Y%m%d-%H%M%S)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/backups/vector-store"
mkdir -p "$DEST"

echo "[1/2] 备份 etcd 元数据快照..."
# 局部禁用 Git Bash 路径转换（否则 /tmp 被改写成 Windows 临时目录，etcdctl 写入失败）
MSYS_NO_PATHCONV=1 docker exec -e ETCDCTL_API=3 kaoyan-etcd \
  etcdctl --endpoints=127.0.0.1:2379 snapshot save /tmp/etcd-snap.db >/dev/null
docker cp kaoyan-etcd:/tmp/etcd-snap.db "$DEST/etcd-snap-$DATE.db"
MSYS_NO_PATHCONV=1 
if [[ "${1:-}" == "--full" ]]; then
  echo "[2/2] 打包 MinIO 向量数据（约 800MB，需几分钟）..."
  docker run --rm \
    -v rag-kaoyan-starterre_minio_data:/data:ro \
    -v "$DEST":/out \
    mongo:7.0 tar czf "/out/minio-data-$DATE.tar.gz" /data
else
  echo "[2/2] 跳过 MinIO 全量打包（加 --full 参数开启）"
fi

echo "备份完成 → $DEST"
ls -lh "$DEST" | tail -6
