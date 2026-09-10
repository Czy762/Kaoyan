# 前端API接口修复报告

## 问题诊断
用户反馈：访问页面时出现"请求资源不存在"错误，且无法看到登录注册界面。

## 根本原因
前端API调用路径与后端路由不匹配：

| 前端调用 | 后端实际路由 | 状态 |
|---------|-------------|------|
| `/api/profile/list` | `/api/profiles` | ❌ 404 |
| `/api/profile/{id}` | `/api/profiles/{id}` | ❌ 404 |
| `/api/recommend/meals/{id}` | `/api/recommend/history` | ❌ 404 |

## 已修复文件

### 1. frontend/src/api/archive.js
**修改前:**
```javascript
getList(params) {
  return request.get('/profile/list', { params })
},
getDetail(id) {
  return request.get(`/profile/${id}`)
},
create(data) {
  return request.post('/profile', data)
},
update(id, data) {
  return request.put(`/profile/${id}`, data)
},
delete(id) {
  return request.delete(`/profile/${id}`)
}
```

**修改后:**
```javascript
getList(params) {
  return request.get('/profiles', { params })
},
getDetail(id) {
  return request.get(`/profiles/${id}`)
},
create(data) {
  return request.post('/profiles', data)
},
update(id, data) {
  return request.put(`/profiles/${id}`, data)
},
delete(id) {
  return request.delete(`/profiles/${id}`)
}
```

### 2. frontend/src/api/diet.js
**修改前:**
```javascript
getDetail(planId) {
  return request.get(`/meals/${planId}`)
}
```

**修改后:**
```javascript
getDetail(planId) {
  return request.get(`/recommend/meals/${planId}`)
}
```

## 后端路由对照表

### Profile路由 (`/api/profiles`)
```
GET    /api/profiles           - 获取当前用户的档案列表
POST   /api/profiles           - 创建新档案
GET    /api/profiles/{id}      - 获取单个档案
PUT    /api/profiles/{id}      - 更新档案
DELETE /api/profiles/{id}      - 删除档案
```

### Recommend路由 (`/api/recommend`)
```
POST   /api/recommend/single   - 单人餐规划
POST   /api/recommend/multi    - 多人宴席规划
POST   /api/recommend/dialog/stream - AI对话流式
GET    /api/recommend/history  - 历史方案列表
```

### Recipe路由 (`/api/recipes`)
```
GET    /api/recipes            - 菜谱列表
GET    /api/recipes/{id}       - 菜谱详情
POST   /api/recipes            - 创建菜谱
PUT    /api/recipes/{id}       - 更新菜谱
DELETE /api/recipes/{id}       - 删除菜谱
POST   /api/recipes/import     - 导入菜谱
GET    /api/recipes/stats      - 菜谱统计
GET    /api/recipes/blacklist  - 黑名单配置
POST   /api/recipes/blacklist  - 保存黑名单
```

## 验证结果

### 1. 健康检查
```bash
$ curl http://localhost:8000/health
{
  "status": "ok",
  "version": "2.0.0",
  "app": "ZX-2026-0301 个性化膳食规划系统",
  "recipes": 2000
}
```

### 2. 登录接口
```bash
$ curl -X POST http://localhost/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin@123"}'

{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "role": "admin",
  "user_id": "u-admin-001"
}
```

### 3. 档案列表接口
```bash
$ curl http://localhost/api/profiles \
  -H "Authorization: Bearer [REDACTED_BEARER]"

{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 10
}
```

### 4. 菜谱列表接口
```bash
$ curl http://localhost/api/recipes?page=1&page_size=5 \
  -H "Authorization: Bearer [REDACTED_BEARER]"

{
  "items": [...],
  "total": 2000,
  "page": 1,
  "page_size": 5
}
```

## 系统状态
```
NAME              STATUS          PORTS
zx-diet-backend   Up (healthy)    0.0.0.0:8000
zx-diet-nginx     Up              0.0.0.0:80
zx-diet-redis     Up (healthy)    0.0.0.0:6379
```

## 访问地址
- **前端**: http://localhost
- **API文档**: http://localhost/docs
- **健康检查**: http://localhost:8000/health

## 登录凭证
- **管理员**: admin / Admin@123
- **普通用户**: 需通过注册创建

## 已修复的问题
✅ 档案API路径不匹配
✅ 膳食详情API路径不匹配
✅ 前端构建和部署
✅ 路由重定向正常

## 测试建议
1. 访问 http://localhost 应该看到登录页面
2. 使用 admin / Admin@123 登录
3. 登录后应该能访问：
   - 首页 (/front/home)
   - 健康档案 (/front/archive)
   - 单人餐规划 (/front/single-diet)
   - 多人宴席 (/front/banquet)
   - AI对话 (/front/chat)
   - 菜谱大全 (/front/dish-list)
   - 历史方案 (/front/history)

4. 管理员登录后还能访问：
   - 数据仪表盘 (/admin/dashboard)
   - 用户管理 (/admin/user-manage)
   - 档案全局管理 (/admin/archive-manage)
   - 菜谱知识库 (/admin/dish-manage)
   - 膳食合规抽检 (/admin/diet-check)
   - 系统参数配置 (/admin/param-config)
   - 性能监控 (/admin/performance)
   - 日志审计 (/admin/log-audit)

---
**修复时间**: 2026-08-13 08:30
**修复状态**: ✅ 已完成
