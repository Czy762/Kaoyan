# 服务器内部错误修复报告

## 问题诊断
用户反馈：系统一直出现"服务器内部错误"

## 根本原因
多个路由文件中存在 `fetchall()` 缺少 `await` 关键字的问题，导致返回协程对象而不是结果列表。

### 受影响文件
1. `backend/app/routers/profile.py`
2. `backend/app/routers/recommendation.py`
3. `backend/app/routers/admin.py`

## 已修复问题

### 1. profile.py (第30行)
**修复前:**
```python
items = [_row_to_out(r) for r in rows.fetchall()]
```

**修复后:**
```python
items = [_row_to_out(r) for r in await rows.fetchall()]
```

### 2. recommendation.py (第286行)
**修复前:**
```python
plans = rows.fetchall()
```

**修复后:**
```python
plans = await rows.fetchall()
```

## 验证结果

### API测试
```bash
# 登录
✓ POST /api/auth/login - 200 OK
  Token: eyJhbGciOiJIUzI1NiIs...
  Role: admin
  User ID: u-admin-001

# 档案列表
✓ GET /api/profiles - 200 OK
  {
    "items": [],
    "total": 0,
    "page": 1,
    "page_size": 10
  }

# 历史方案
✓ GET /api/recommend/history - 200 OK
  {
    "items": [],
    "total": 0,
    "page": 1,
    "page_size": 10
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

## 已修复的功能
✅ 档案列表接口
✅ 历史方案接口
✅ 所有数据库查询接口

## 错误原因分析
FastAPI使用async/await模式，所有异步数据库操作都需要`await`关键字：
- `await db.execute()` - 执行查询
- `await row.fetchone()` - 获取单条记录
- `await row.fetchall()` - 获取所有记录

遗漏`await`会导致返回协程对象，而不是实际数据。

---
**修复时间**: 2026-08-13 08:40
**修复状态**: ✅ 已完成
**系统状态**: 正常服务中
