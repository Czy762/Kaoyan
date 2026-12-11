# 向量库状态不一致：原因、应急与永久修复

> 现象：`collection not found[knowledge_embeddings]`、`load_collection` 长时间卡住、
> 问答"检索不到任何资料"但文档管理页里文档都还在。

## 1. 数据到底存在哪

| 位置 | 存什么 | 体积量级 | 丢了会怎样 |
| --- | --- | --- | --- |
| etcd | 集合定义、segment 元信息、checkpoint | 几 MB | **寻址表没了**：集合"凭空消失" |
| MinIO | 向量 + 标量的 segment 文件 | 几百 MB，占 99% | 段读不出来，load 失败 |
| `milvus_data` 卷 | 本地 WAL（rocksmq）、临时文件 | 几十 MB | 未落盘的写入丢失 |
| `backups/vector-store/embeddings.npz` | 本项目自建的向量缓存（可选项） | 13 MB | 只影响恢复速度，不影响正确性 |

所以"Milvus 只有元数据、数据在 MinIO"方向对了一半：**向量确实在 MinIO，
但 etcd 是它的目录**。目录丢了，数据还在也读不到——看起来就像"数据丢了"。

关键结论：**MongoDB 的 `knowledge_documents` 才是事实来源，向量只是它的派生索引。**
索引可以随时重建，所以不需要抢救 MinIO，也不需要备份几百 MB 的向量文件。

## 2. 为什么会反复出现

按本项目实际踩坑顺序：

1. `docker compose down -v` 或手工删单个卷 —— etcd 被清、MinIO 还在（或反之），状态必然错位。
2. 非优雅停机（默认 10s 就 SIGKILL）—— etcd 最新 revision 没落盘，集合元数据回退。
3. etcd 自动压缩用 revision 模式 —— 低频更新的键（集合定义只写一次）被整键清掉。
   已在 `docker-compose.yml` 改成 `periodic` 模式。
4. 重灌期间重启容器 —— flush 被打断，段写了一半。

## 3. 为什么重灌这么慢，以及怎么绕过

向量由本地 bge-m3 在 CPU 上推理：本机（8 核）实测 **3201 块约 34 分钟**
（单块 500 字约 1.6 秒，3 路并发已把 CPU 打满，再并发只会互相抢核）。

但同一段文本 + 同一模型 = 同一个向量，是确定性的。所以修复时先把算过的向量
按"内容哈希"缓存到 `backups/vector-store/embeddings.npz`（宿主机 bind，
清 Milvus 卷、`down -v` 都不会删）。实测同一份数据：

| 场景 | 耗时 |
| --- | --- |
| 首次全量重建（必须推理） | 34 分钟 |
| 命中缓存恢复（清库后重建） | **6.5 秒** |
| 日常增量（只缺几块） | 秒级 |

只有"新文档"或"内容变更的块"才真正跑推理，其余直接灌库。

## 4. 应急：一条命令

```bash
# 只体检，不写入（不一致时退出码 1）
docker compose exec backend python /app/scripts/vector_store_doctor.py --check

# 增量补齐：只写"缺的块"和"内容变了的块"
docker compose exec backend python /app/scripts/vector_store_doctor.py

# 缓存没建过时，先从现有 Milvus 抄一份（之后恢复就是秒级）
docker compose exec backend python /app/scripts/vector_store_doctor.py --warm-cache

# 最后手段：集合存在但永远 load 不出来 —— 删库重建
docker compose exec backend python /app/scripts/vector_store_doctor.py --rebuild
```

旧的 `vectorize_all.py` 仍然可用（已改为同一套逻辑的兼容入口，不再全量重灌）：

```bash
docker compose exec backend python /app/scripts/vectorize_all.py
```

管理端也可触发：`POST /api/admin/kb-health/vector-repair?force=false`，
进度用同一路径 GET 轮询（`state` = idle/running/done）。

## 5. 永久修复：让它自己恢复

1. **启动自愈**（`backend/app/main.py`）：服务启动 120s 后自动体检一次，
   集合缺失 / 行数低于期望 60% → 后台按 Mongo 重建；只缺几块 → 增量补齐。
   全程不阻塞对外服务（检索本身有 BM25 兜底）。
   开关：`VECTOR_SELF_HEAL=0` 关闭，`VECTOR_SELF_HEAL_DELAY_SECONDS` 调延迟。
2. **向量缓存**（`services/vector_store.py`）：修复时顺带把向量写进宿主机缓存，
   下次再被清库只需 6~10 秒，不用重跑半小时推理。
3. **跨进程互斥锁**（MongoDB `system_locks`）：启动自愈和手动修复不会同时删库重建，
   避免"两边互相打断、越修越坏"。锁 1 小时后自动过期，进程崩溃不会永久卡死。
4. **单一分块实现**（`services/chunking.py`）：入库、重灌、自愈共用一套分块与
   `chunk_id` 规则，重跑天然幂等，不会写重复向量。
5. **优雅停机**：etcd / Milvus 已加 `stop_grace_period`（60s / 120s），
   避免默认 10s 被 SIGKILL。
6. **etcd 压缩模式**：`periodic + 1h`，不再按 revision 整键清除。

## 6. 什么时候还需要 etcd 快照

日常不需要——有缓存后恢复只要几秒，重建也可用 `--warm-cache` 预热。
快照只在"Mongo 也坏了"时才不可替代，所以备份优先级是：**MongoDB > etcd > MinIO**。

```bash
bash scripts/backup_vector_store.sh          # 只备份 etcd（几 MB）
bash scripts/backup_vector_store.sh --full   # 连 MinIO 一起打包（约 800MB）
```

## 7. 不要做的事

- 不要用 `docker compose down -v`（`-v` 会删卷）。
- 不要在向量化期间 `docker restart`（会打断 flush）。
- 不要只删 etcd 卷而不删 MinIO 卷（或反过来）——要么都留，要么都删后重灌。
- 不要同时开两个修复任务（有锁会挡，但会浪费时间）。
