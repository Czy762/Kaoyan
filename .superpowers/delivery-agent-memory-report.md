# Agent / 记忆 / 安全核心交付报告

日期：2026-08-13

## 状态

已完成代码实现。按用户要求未新增或运行测试，也未进行代码评审。

本次仅新增 `backend/app/agents`、`backend/app/memory`、`backend/app/safety`、`backend/app/multimodal` 下的核心模块；未修改 `main.py`、`core/config.py`、requirements、routers、infrastructure 或 `.env`。

## 已实现

- Pydantic 2 的 `AgentContext`、`AgentResult`、`TurnResult`、意图、证据、营养、规划和医生饮食分析模型。
- `AgentOrchestrator` 按意图生成最小任务图；Memory/Retrieval 独立节点通过 `asyncio` 并发；所有节点结果强制校验 `turn_id/profile_id/profile_version`。
- 普通问答仅调用 Answer Agent；个性化、检索、营养、计划、医疗饮食和食物图片搜索只启用所需节点。
- OpenAI-compatible 多模态客户端：流式文本、Pydantic structured output、文字/图片/音频内容块。
- Answer Agent 只接收 effective profile、相关近期变化、检索证据、营养结果、Doctor 结果、正式候选菜谱和严格 recipe ID allowlist。
- 三层记忆模型、长期确认规则、近期权重、30 天归档、相关性筛选和全局优先级。
- 三次来自不同来源的一致确认只产生 `PromotionProposal`，仍要求用户确认，不自动写入长期事实。
- Redis 工作记忆接口通过 `JsonKeyValueStore` Protocol 注入，不创建具体连接。
- 中文食材别名、描述内实体归一化、allergen family 展开和多人硬约束并集。
- 前置/后置安全校验、unknown/disabled/incomplete/uncertain fail-closed、正式菜谱回查模型和 `RecipeAllowlist` 严格子集校验。
- Doctor Agent 仅做饮食分析，不诊断、不提供处方或用药调整；低置信、单位缺失或歧义先请求确认。
- 食物图片只产出菜谱库搜索词与可见食材，不直接生成菜谱或推荐。

## 文件

### Agent

- `backend/app/agents/models.py`
- `backend/app/agents/ports.py`
- `backend/app/agents/router.py`
- `backend/app/agents/specialists.py`
- `backend/app/agents/answer.py`
- `backend/app/agents/orchestrator.py`
- `backend/app/agents/__init__.py`

### 记忆

- `backend/app/memory/models.py`
- `backend/app/memory/policy.py`
- `backend/app/memory/ports.py`
- `backend/app/memory/working.py`
- `backend/app/memory/service.py`
- `backend/app/memory/__init__.py`

### 安全

- `backend/app/safety/models.py`
- `backend/app/safety/normalization.py`
- `backend/app/safety/validator.py`
- `backend/app/safety/__init__.py`

### 多模态

- `backend/app/multimodal/models.py`
- `backend/app/multimodal/client.py`
- `backend/app/multimodal/analyzer.py`
- `backend/app/multimodal/__init__.py`

## 需由主应用集成的接口

1. 构造 `OpenAICompatibleMultimodalClient(MultimodalClientSettings.from_env())`，注入 `AnswerAgent` 与 `DoctorAgent`。
2. 为 `MemoryService` 注入 `DurableMemoryStore` 与 `WorkingMemoryStore`；Redis 可通过 `RedisWorkingMemoryStore(JsonKeyValueStore)` 适配现有异步客户端。
3. 分别实现并注入 `RetrievalPort`、`NutritionPort`、`PlannerPort`。
4. 从正式档案构建每位参与者的 `SafetyConstraint`。任何未知/未确认约束会使推荐路径失败关闭。
5. 检索结果的 `Evidence.recipe` 或 `AgentContext.candidate_recipes` 必须来自正式菜谱回查；必须显式设置 `is_enabled=True` 和 `safety_complete=True`。
6. 路由层创建 `AgentContext` 后调用 `AgentOrchestrator.run()`，SSE 场景调用 `AgentOrchestrator.stream()`。
7. 食物图片先调用 `MultimodalAnalyzer.analyze_food_image()`，确认后把 `search_terms` 写入 `AgentContext.food_search_terms` 再进入检索。
8. 体检图片先调用 `MultimodalAnalyzer.extract_medical_report()`；`needs_confirmation=True` 时不得写入正式档案或进入持续约束。

## 环境变量

客户端代码支持以下变量，并兼容现有 LLM 变量作为回退：

```dotenv
MULTIMODAL_API_KEY=
MULTIMODAL_API_BASE=
MULTIMODAL_MODEL=
```

若未设置，分别回退到 `OPENAI_API_KEY`、`LLM_API_BASE`、`LLM_MAIN_MODEL`。遵照任务范围，本次未改 `.env`、`.env.example` 或 `core/config.py`。
