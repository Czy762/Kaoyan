# Kaoyan RAG Assistant — 多智能体考研学习助手

> 基于 **RAG + 多智能体编排** 的全栈学习平台：
> 意图路由分发多个专家智能体、公共/个人双层知识库与多租户数据隔离、
> 规则引擎 + LLM 双层的知识库运维体系，支持知识库答疑（证据溯源）、
> AI 出题判分、错题本、学习计划等功能。

**技术栈**：FastAPI · Vue 3 · MongoDB · Milvus 2.4 · Redis · Docker Compose · 本地 Embedding (bge-m3) · 云端 LLM

---

## 架构一览

```
用户 ──► 前端 Vue 3 (Nginx)
              │ /api
              ▼
        FastAPI 网关 ──► 意图路由 IntentRouter
              │                ├─► 检索问答智能体 (RAG)
              │                ├─► 真题讲解 / 错因分析
              │                ├─► 备考规划 (StudyPlanner)
              │                └─► AI 出题 (QuizAgent, RAG 增强出题)
              ▼
   ┌──────────┼──────────┬──────────┐
   ▼          ▼          ▼          ▼
 MongoDB    Milvus     Redis      Embedding
 (业务数据)  (向量检索)  (缓存/会话)  (bge-m3 本地服务)
   │          │
   └── RRF 双路融合检索：向量路 + BM25 路 → 合并 → 关键词重排
```

## 核心技术设计

### 1. 多智能体编排（意图路由 → 专家智能体）

用户一条消息，先经规则路由判定意图（问答/讲解/规划/出题/错因分析），
再分发给对应专家智能体，共享同一套 `RetrievalPort` 检索端口与
`AgentContext` 上下文。新增智能体只需注册路由，不侵入编排层。

### 2. 多租户数据隔离（三层防御）

管理员维护公共资料库（`owner_id=public`），学生可上传个人笔记
（`owner_id=用户ID`）。检索自动合并「公共 + 本人」，学生无感知：

| 层 | 机制 |
|---|---|
| 向量检索 | Milvus schema 加 `owner_id` 字段，filter `owner_id in ["public", uid]` |
| 文本检索 | Mongo 查询 `owner_id: {$in: [...]}` |
| 文件读写 | 详情/预览/下载端点统一校验归属，越权返回 404（与不存在同响应，防枚举） |

实测：A 上传的笔记在 A 的检索中排第一，B 的检索结果完全不含。

### 3. 管理员 Copilot：规则引擎 + LLM 双层设计

- **预警产生靠规则**（可解释、零漏报）：向量一致性、页码可溯源率、
  禁用比例、入库停滞、24h 错误日志，5 条规则 3 秒扫全库
- **对话解释靠 LLM**：意图路由 → 实时取数 → 模型只负责把结构化数据
  组织成人话，prompt 明令禁止编造数字
- 预警、管理员操作全部写审计日志形成闭环；同预警合并计数防刷屏

### 4. 账号安全与找回密码

项目没有邮件/短信通道，所以不做一个"点了发不出信"的按钮，而是走能闭环的人工核验流程：

| 环节 | 实现 |
|---|---|
| 用户申请 | 登录页「忘记密码？」填账号与联系方式，落一条 `password_reset_requests` |
| 管理员发码 | 后台「忘记密码申请」核对身份后生成 8 位一次性码（剔除 I/O/0/1，口头转述不会听错） |
| 用户改密 | 用码设置新密码；成功后该用户此前签发的所有 token 立即失效 |

安全细节：库里只存 `sha256(code)`；30 分钟过期；用后即废；连续输错 5 次作废；
申请接口无论账号是否存在都返回同一句提示（防枚举）；两个公开端点按 IP 限流。
JWT 增加了 `iat`，改密时写 `pwdchg:{uid}` 时间戳，校验时 `iat` 早于该时间戳即判定登录态过期。

### 5. Milvus 元数据丢失的排查与恢复

一次容器操作误删了 etcd 中的集合元数据（collection 定义丢失）。
排查过程中验证了「元数据重组」和「段文件移植」两条恢复路线均不可行
（服务端 protobuf 未随客户端分发、段文件为私有 binlog 格式），
最终以「重建集合 + 数据重灌」收尾（3190 块 40 分钟），并落地三件加固：

- etcd 快照备份脚本 + 定时任务
- 健康巡检规则「向量库与文档库不一致」——同类事故未来会主动预警
- 摸清 Milvus insert 不 flush 即丢的机制，重灌脚本改为 upsert + 结尾 flush

## 性能优化

| 优化 | 手段 | 效果 |
|---|---|---|
| 后台批量操作卡顿 | Milvus 同步由逐篇「新建连接+flush」改为单连接 `in` 过滤批量操作 | 8 篇 toggle 8-24s → **3.15s** |
| 检索质量 | RRF 双路融合 + 关键词分级重排 + 按科目硬过滤 | 数学请求不再召回政治资料 |
| 错题回流 | 逐条 insert_one → insert_many | 批量判分一次入库 |

## 快速启动

```bash
# 1. 配置密钥（API key 走 .env，不入 git）
cp .env.example .env   # 填入 LLM / 多模态 / Embedding 的 key

# 2. 启动全栈（前端/后端/Mongo/Milvus/Redis/MinIO/Embedding）
docker compose up -d

# 3. 导入考研资料 → 向量化
#    把资料放进 data/kaoyan/<科目>/ 后：
docker compose exec backend python /app/scripts/vectorize_all.py

# 4. 访问 http://localhost:8081
```

> 讲义数据不在仓库中（体积与版权考虑，`data/` 已被 .gitignore 排除）。

## 目录结构

```
backend/app/agents/          # 意图路由 + 专家智能体（检索/出题/规划/错因分析）
backend/app/services/        # 知识库/巡检/质检/学习计划等服务层
backend/app/retrieval/       # RRF 双路融合检索适配器
backend/app/infrastructure/  # Mongo / Milvus 基础设施封装
frontend/src/views/front/    # 学生端（问答/题目本/计划/知识库）
frontend/src/views/admin/    # 管理端（仪表盘/知识库管理/管理助手/日志审计）
scripts/                     # 批量入库 / 向量化 / 备份脚本
```
