# 后端总集成与环境配置交付报告

日期：2026-08-13

## 状态

已完成代码与对应环境配置。按用户要求未新增、未运行测试，也未进行代码评审。

## 已接入路由

- `GET /api/conversations`
- `GET /api/conversations/{id}`
- `POST /api/conversations/{id}/turns`
  - Bearer 认证；接收 `message/profile_ids/attachments`
  - SSE 支持 `accepted/clarification/token/plan_patch/memory_candidate/warning/completed/error`
  - Mongo 持久化用户/助手消息、正式 recipe IDs、引用占位、Agent 指标；Redis 保存工作会话状态
- `POST /api/uploads`
  - `kind=food|medical_report`、`profile_id`、MIME/大小校验、临时文件清理
  - 统一 OpenAI-compatible 多模态模型；低置信体检字段返回 `confirmations`
  - 医疗输出限定为饮食分析，不做诊断、处方或用药建议
- `POST /api/uploads/transcriptions`
  - 优先复用多模态音频能力，失败时使用独立 ASR 配置
- `POST /api/plans/{id}/adjustments`
- `POST /api/plans/{id}/save`
- `DELETE /api/plans/{id}`
  - owner scope、expected_version、Mongo enabled recipe 回查、SafetyEngine/allowlist 门禁、版本快照
- `POST /api/period-plans`
- `GET /api/period-plans/{id}`
- `POST /api/period-plans/{id}/replan`
- `POST /api/period-plans/{id}/locks`
- `POST /api/period-plans/{id}/checkins`
- `GET /api/period-plans/{id}/nutrition`
  - 支持 3/7/30 天、owner scope、expected_version、Redis Idempotency-Key、锁定/局部重规划/打卡/营养趋势
- 现有 `/api/recommend/single`、`/api/recommend/multi` 保留兼容，并增加 Mongo 正式启用菜谱及安全门禁、Mongo 计划持久化。
- 修复 `routers/eval.py` 中异步 `get_blacklist_config()` 未 await。

## 持久化与运行时

- PyMongo `AsyncMongoClient` 生命周期和索引初始化。
- 集合：`users`、`profiles`、`memory_items`、`conversations`、`recipes`、`knowledge_documents`、`meal_plans`、`plan_versions`、`checkins`、`medical_reports`、`agent_runs`、`audit_logs`、`outbox_events`，另含运行时 `uploads`、`period_plans`。
- Redis：working memory、conversation/session、JSON 状态、缓存基础能力、幂等键。
- Milvus：生命周期与健康检查，注入 `MilvusHybridSearchAdapter`。
- Planning/period planning 采用 lifespan 内延迟导入；不可用时相关功能返回 503，不影响应用导入。
- 现有 SQLite 保留为 legacy/迁移兼容输入；新增运行时数据优先写 Mongo。

## 环境项

`.env.example` 已加入：

- `MULTIMODAL_API_KEY/BASE/MODEL`
- `EMBEDDING_API_KEY/BASE/MODEL`
- `ASR_API_KEY/BASE/MODEL`
- Mongo URI、database、connect/server-selection/socket timeout 与所有 collection 名称
- Milvus URI/token/connect timeout、recipe/knowledge collection、`SEARCH_INDEX_VERSION`
- Redis URL/DB/connect/socket timeout/max connections/key prefix、cache/working-memory/idempotency TTL
- `MODEL_TIMEOUT_SECONDS`、上传大小/目录、体检置信阈值、Agent 节点超时

模板中未写入真实密钥。

## 容器配置

`docker-compose.yml` 已配置：

- MongoDB 单节点 replica set 与一次性初始化容器
- Milvus standalone + etcd + MinIO
- Redis AOF
- backend/frontend
- 依赖顺序、healthcheck、端口和具名持久卷
- 保留原 `zx-diet-data`、`zx-diet-redis` 卷名；新增 Mongo/Milvus/etcd/MinIO 卷

`Dockerfile.backend` 已创建上传临时目录并移除构建层中无效的密钥 ENV 展开。

## 依赖

现有 `backend/app/requirements.txt` 已包含运行所需的 `fastapi`、`uvicorn`、`pymongo>=4.11`、`redis`、`pymilvus`、`openai`、`python-multipart`、`pydantic-settings` 等，无需增加真实凭据或额外本地服务包。

## 尚需部署时动态联调

- 配置实际 OpenAI-compatible 多模态、Embedding、可选 ASR 服务及密钥。
- 执行现有迁移/摄取脚本，将 legacy 用户、档案、菜谱及向量数据迁入 Mongo/Milvus；新运行时对缺少 Mongo profile/recipe 的请求会按安全策略失败关闭。
- 首次 Compose 启动需等待 Mongo replica set 初始化与 Milvus/MinIO/etcd 就绪。
- Milvus dense/sparse 字段名需与实际摄取 schema 保持为 `dense_vector/sparse_vector/recipe_id`。
- 本次遵照用户要求未执行测试、容器构建或动态 API 联调。
