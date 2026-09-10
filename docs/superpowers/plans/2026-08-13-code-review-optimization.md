# 项目代码审查与优化计划

> **For agentic workers:** 使用 superpowers:subagent-driven-development 或 superpowers:executing-plans 来按任务执行此计划。

**Goal:** 审查现有代码，发现潜在问题，进行小幅度优化，提升代码质量和系统稳定性

**Architecture:** 分模块审查后端Python代码和前端Vue代码，识别代码异味、潜在bug、性能问题，提供优化建议

**Tech Stack:** Python 3.11, FastAPI, Vue 3, Docker

## Global Constraints
- 不大幅修改现有代码结构
- 保持向后兼容性
- 只进行小幅度优化和修复
- 所有修改需经过测试验证

---

### Task 1: 后端代码结构审查

**Files:**
- Review: `backend/app/main.py`
- Review: `backend/app/core/config.py`
- Review: `backend/app/core/db.py`
- Review: `backend/app/core/security.py`

- [ ] **Step 1: 审查 main.py**

检查项:
- 路由注册是否完整
- lifespan事件处理是否正确
- 异常处理是否完善

```python
# 检查点:
# 1. 所有router是否已注册
# 2. lifespan是否正确初始化和清理
# 3. CORS配置是否合理
```

- [ ] **Step 2: 审查 config.py**

检查项:
- 环境变量是否全部定义
- 默认值是否合理
- 配置是否安全

- [ ] **Step 3: 审查 db.py**

检查项:
- 数据库连接是否正确管理
- 异步操作是否全部await
- 异常处理是否完善

- [ ] **Step 4: 审查 security.py**

检查项:
- JWT生成和验证是否正确
- 密码哈希是否安全
- token过期处理

---

### Task 2: 后端路由审查

**Files:**
- Review: `backend/app/routers/auth.py`
- Review: `backend/app/routers/recommendation.py`
- Review: `backend/app/routers/profile.py`
- Review: `backend/app/routers/admin.py`

- [ ] **Step 1: 审查 auth.py**

检查项:
- 登录/注册逻辑是否正确
- 密码验证是否安全
- token生成和验证

- [ ] **Step 2: 审查 recommendation.py**

检查项:
- 单人餐和多人宴席逻辑
- 错误处理
- 权限验证

- [ ] **Step 3: 审查 profile.py**

检查项:
- CRUD操作是否正确
- 权限控制
- 数据验证

- [ ] **Step 4: 审查 admin.py**

检查项:
- 管理员功能完整性
- 审计日志
- 性能监控

---

### Task 3: 后端服务层审查

**Files:**
- Review: `backend/app/services/recipe_db.py`
- Review: `backend/app/services/faiss_indexer.py`
- Review: `backend/app/services/rag_recommender.py`
- Review: `backend/app/services/cache_service.py`

- [ ] **Step 1: 审查 recipe_db.py**

检查项:
- 菜谱CRUD操作
- FAISS索引构建
- 黑名单过滤

- [ ] **Step 2: 审查 faiss_indexer.py**

检查项:
- 向量检索正确性
- 索引持久化
- 性能优化

- [ ] **Step 3: 审查 rag_recommender.py**

检查项:
- RAG推荐逻辑
- 多阶段检索
- 结果排序

- [ ] **Step 4: 审查 cache_service.py**

检查项:
- Redis缓存使用
- 缓存策略
- 过期处理

---

### Task 4: 后端Schema审查

**Files:**
- Review: `backend/app/schemas/__init__.py`
- Review: `backend/app/schemas/auth.py`
- Review: `backend/app/schemas/profile.py`

- [ ] **Step 1: 审查 schema定义**

检查项:
- Pydantic模型是否完整
- 字段验证是否合理
- 类型定义是否准确

- [ ] **Step 2: 检查重复定义**

检查项:
- 是否有重复的schema
- 是否可以提取公共部分

---

### Task 5: 前端代码审查

**Files:**
- Review: `frontend/src/App.vue`
- Review: `frontend/src/main.js`
- Review: `frontend/src/router/index.js`
- Review: `frontend/src/utils/request.js`

- [ ] **Step 1: 审查 App.vue**

检查项:
- 根组件结构
- 全局样式
- 异常处理

- [ ] **Step 2: 审查 main.js**

检查项:
- 插件注册顺序
- 全局配置
- 错误处理

- [ ] **Step 3: 审查 router**

检查项:
- 路由配置完整性
- 守卫逻辑
- 权限控制

- [ ] **Step 4: 审查 request.js**

检查项:
- Axios配置
- 拦截器逻辑
- 错误处理
- SSE流式支持

---

### Task 6: 前端组件审查

**Files:**
- Review: `frontend/src/components/FrontLayout.vue`
- Review: `frontend/src/components/AdminLayout.vue`
- Review: `frontend/src/components/BreadCrumb.vue`

- [ ] **Step 1: 审查 FrontLayout**

检查项:
- 布局结构
- 导航菜单
- 用户信息展示
- 退出登录逻辑

- [ ] **Step 2: 审查 AdminLayout**

检查项:
- 后台布局结构
- 菜单配置
- 权限控制

- [ ] **Step 3: 审查 BreadCrumb**

检查项:
- 面包屑逻辑
- 路由匹配

---

### Task 7: 前端视图审查

**Files:**
- Review: `frontend/src/views/login/Login.vue`
- Review: `frontend/src/views/front/Home.vue`
- Review: `frontend/src/views/front/SingleDiet.vue`

- [ ] **Step 1: 审查 Login.vue**

检查项:
- 表单验证
- 登录逻辑
- 注册功能
- 错误提示

- [ ] **Step 2: 审查 Home.vue**

检查项:
- 首页布局
- 卡片导航
- 历史记录显示

- [ ] **Step 3: 审查 SingleDiet.vue**

检查项:
- 表单配置
- 方案生成
- 营养图表显示

---

### Task 8: API接口测试

- [ ] **Step 1: 测试认证接口**

```bash
# 登录测试
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin@123"}'

# 注册测试
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"test123","display_name":"测试用户"}'
```

- [ ] **Step 2: 测试菜谱接口**

```bash
# 获取菜谱列表
curl http://localhost:8000/api/recipes?page=1&page_size=5

# 获取单个菜谱
curl http://localhost:8000/api/recipes/dish-0001
```

- [ ] **Step 3: 测试推荐接口**

```bash
# 单人餐推荐
curl -X POST http://localhost:8000/api/recommend/single \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"profile_id":"test","meal_type":"lunch"}'
```

---

### Task 9: 性能优化检查

- [ ] **Step 1: 检查数据库查询**

审查项:
- 是否有N+1查询问题
- 索引是否合理
- 查询是否优化

- [ ] **Step 2: 检查缓存策略**

审查项:
- 热点数据是否缓存
- 缓存过期策略
- 缓存穿透/击穿/雪崩处理

- [ ] **Step 3: 检查前端性能**

审查项:
- 组件是否懒加载
- 路由是否代码分割
- 打包体积是否优化

---

### Task 10: 安全问题审查

- [ ] **Step 1: 检查认证安全**

审查项:
- 密码存储是否加密
- token是否安全存储
- 登录尝试限制

- [ ] **Step 2: 检查权限控制**

审查项:
- 角色权限是否完整
- 接口是否验证权限
- 越权访问防护

- [ ] **Step 3: 检查输入验证**

审查项:
- SQL注入防护
- XSS防护
- 输入长度限制

---

### Task 11: 代码质量优化

- [ ] **Step 1: 统一错误处理**

检查项:
- 是否统一使用HTTPException
- 错误信息是否友好
- 日志记录是否完善

- [ ] **Step 2: 统一日志格式**

检查项:
- 日志级别是否合理
- 日志内容是否完整
- 敏感信息是否脱敏

- [ ] **Step 3: 代码注释优化**

检查项:
- 关键逻辑是否有注释
- 函数是否有文档字符串
- 复杂逻辑是否有说明

---

### Task 12: 文档完善

- [ ] **Step 1: 检查README**

检查项:
- 项目描述是否清晰
- 安装步骤是否完整
- API文档是否更新

- [ ] **Step 2: 检查API文档**

检查项:
- Swagger UI是否可访问
- 接口描述是否完整
- 示例是否准确

---

## 优化报告模板

完成审查后，生成以下报告：

### 1. 问题清单
| 优先级 | 文件 | 问题描述 | 建议修改 |
|--------|------|----------|----------|
| 高 | xxx.py | xxx问题 | xxx修改 |
| 中 | xxx.vue | xxx问题 | xxx修改 |
| 低 | xxx.js | xxx问题 | xxx修改 |

### 2. 性能建议
- 数据库查询优化建议
- 缓存策略优化建议
- 前端性能优化建议

### 3. 安全建议
- 认证安全建议
- 权限控制建议
- 输入验证建议

### 4. 代码质量建议
- 代码结构优化建议
- 错误处理优化建议
- 日志规范建议

---

## Self-Review Checklist

- [ ] 所有后端文件已审查
- [ ] 所有前端文件已审查
- [ ] API接口已测试
- [ ] 性能问题已检查
- [ ] 安全问题已检查
- [ ] 代码质量已评估

---

## Execution Handoff

Plan complete. Two execution options:

**1. Subagent-Driven (recommended)** - 按任务分发子agent，逐个审查和优化

**2. Inline Execution** - 在当前会话中批量执行审查

Which approach?
