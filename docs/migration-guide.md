# 旧存储迁移指南

本工具把当前可发现的 SQLite 与 UTF-8 JSON 数据转换为 MongoDB 文档，并通过 MongoDB outbox 安排菜谱的 Milvus embedding/index 任务。旧 SQLite 始终以 `mode=ro` 打开；JSON 始终显式使用 UTF-8。迁移和回滚命令都不会改写、移动或删除 SQLite、JSON、FAISS、MongoDB 或 Milvus 数据。

## 1. 前置环境

- Python 3.11+，已安装 `backend/app/requirements.txt`。
- MongoDB 可访问，账户拥有目标数据库的集合与索引写权限。
- Milvus 可选在线；若暂时不可用，正式迁移仍会将真实索引任务记录到 `outbox_events`，状态为 `pending`，不会伪造 embedding。
- 从 `scripts/migration.env.example` 复制临时环境配置，并按部署环境填写连接信息。`LEGACY_JSON_PATHS` 使用操作系统路径分隔符；也可在 CLI 中重复传入 `--json-path`。

## 2. 备份顺序

在 dry-run 前完成并校验备份，顺序如下：

1. 停止会写入旧 SQLite/JSON/FAISS 的旧应用实例。
2. 复制 SQLite 文件（包括同目录下存在的 `-wal` 与 `-shm`），对副本计算 SHA-256。
3. 复制全部 JSON 菜谱、档案、对话和计划文件，计算 SHA-256。
4. 复制旧 FAISS 索引及其元数据，计算 SHA-256。
5. 对 MongoDB 目标数据库执行迁移前备份；若 Milvus 已有同名集合，也先备份该集合。
6. 将以上备份设为只读并记录存放路径、时间和校验和。

## 3. Dry-run（零写入）

PowerShell 示例：

```powershell
python scripts/migrate_to_mongo.py --dry-run --batch-size 200 `
  --sqlite-path data/diet.db `
  --json-path data/sample_recipes.json `
  --json-path data/sample_profiles.json `
  --json-path data/test_dialogs.json `
  --json --report-file migration-dry-run.json
```

Dry-run 会完整读取、解析、转换和检查：唯一 ID、owner 引用、plan→recipe 引用、非法字段、中文编码、有效 BMI 输入以及营养字段来源；不会连接或写入 MongoDB/Milvus。退出码 `0` 表示源数据无 fatal 问题，`2` 表示迁移输入或转换存在 fatal 问题。

转换规则：菜谱 `id` 统一为 `recipe_id`；所有文档保留 `legacy_source_id` 与 `_migration.source_*`。幂等键由 source ID、源名称、源类型和 transform version 生成。BMI 仅在身高和体重都为正数时重新计算。缺失营养值不会补 `0`，而是省略字段并设置 `nutrition.estimated=true`。

## 4. 正式迁移

确认 dry-run 的 `fatal_errors` 为空后执行：

```powershell
python scripts/migrate_to_mongo.py --execute --batch-size 200 `
  --sqlite-path data/diet.db `
  --json-path data/sample_recipes.json `
  --json-path data/sample_profiles.json `
  --json-path data/test_dialogs.json `
  --mongodb-uri mongodb://localhost:27017 `
  --mongodb-database shanshi `
  --milvus-uri http://localhost:19530 `
  --json --report-file migration-execute.json
```

写入使用 PyMongo Async 的批量 upsert，并为 `_migration.key` 建立唯一索引。相同源数据第二次运行会计入 `unchanged`。MongoDB 菜谱写入后会幂等写入 `outbox_events`；真实 worker 生成 embedding 并写入 Milvus 后，应把相应事件更新为完成状态。

## 5. 验证

```powershell
python scripts/validate_migration.py `
  --sqlite-path data/diet.db `
  --json-path data/sample_recipes.json `
  --json-path data/sample_profiles.json `
  --json-path data/test_dialogs.json `
  --mongodb-uri mongodb://localhost:27017 `
  --mongodb-database shanshi `
  --milvus-uri http://localhost:19530 `
  --json --report-file migration-validation.json
```

验证覆盖源/目标数量、唯一 ID、owner 引用、菜谱校验和、中文菜名样本、plan→recipe 引用，以及 Mongo/Milvus/outbox 数量。菜谱必须存在于 Milvus 或有真实 pending outbox 事件；两者都不存在属于 fatal mismatch。退出码 `0` 为通过，`3` 为 fatal mismatch 或目标不可访问。

## 6. 安全回滚

回滚只生成一个新的 legacy 环境 override 文件，且要求显式确认；它不会切换进程、覆盖已有文件或删除 MongoDB/Milvus 数据：

```powershell
python scripts/rollback_storage_config.py --confirm-legacy-rollback `
  --output .env.legacy-rollback `
  --sqlite-path backups/diet.db `
  --json-path backups/sample_recipes.json `
  --json-path backups/sample_profiles.json `
  --faiss-index-path backups/faiss_index
```

生成后人工复核路径和备份校验和，再由发布流程显式加载该 override 并重启旧运行时。回滚命令失败或目标文件已存在时退出码为 `4`。
