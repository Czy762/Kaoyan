# ZX-2026-0301 一键部署指南

## 快速开始

### Windows 用户
双击运行 `deploy.bat` 即可一键部署所有服务。

### PowerShell 用户
```powershell
.\deploy.ps1
```

### Linux/Mac 用户
```bash
chmod +x deploy.sh
./deploy.sh
```

## 部署选项

### 使用云端模型 API（默认）
```powershell
.\deploy.ps1
# 或
docker compose up -d
```

### 使用本地 Ollama（需要 GPU）
```powershell
# 1. 安装 Ollama
.\deploy.ps1 -UseLocalAI

# 2. 或者手动启动
ollama pull qwen2.5:7b
.\start_ai_service.bat
```

## 服务说明

| 服务 | 端口 | 说明 |
|------|------|------|
| 前端 | 80 | Web 界面 |
| 后端 API | 8000 | FastAPI 服务 |
| MongoDB | 27017 | 数据库 |
| Redis | 6379 | 缓存 |
| Milvus | 19530 | 向量搜索 |
| 嵌入服务 (本地) | 9997 | 本地 bge-m3 embedding |
| AI 服务 (云端) | - | Agnes API（对话 agnes-2.5-pro）+ 阿里云 DashScope（多模态 qwen3.5-omni-flash） |

## 常用命令

```powershell
# 查看所有服务状态
docker compose ps

# 查看日志
docker compose logs -f

# 重启所有服务
docker compose restart

# 停止所有服务
docker compose down

# 重新启动
docker compose up -d

# 只重启后端
docker compose restart backend

# 只重启前端
docker compose restart frontend
```

## 访问地址

- **前端**: http://localhost
- **API 文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health
- **AI 服务 (本地)**: http://localhost:11434

## 登录凭证

- 管理员: `admin` / `Admin@123`
- 普通用户: 通过注册创建

## 常见问题

### Q: 如何切换 AI 服务？
A: 编辑 `.env` 文件（对话 / 多模态 / 嵌入三条通道独立配置）：
- 对话（Agnes API）: `https://apihub.agnes-ai.com/v1`，模型 `agnes-2.5-pro`
- 多模态（阿里云 DashScope）: `https://dashscope.aliyuncs.com/compatible-mode/v1`，模型 `qwen3.5-omni-flash`
- 嵌入（本地 bge-m3，默认）: `http://embedding:9997/v1`，模型 `bge-m3`（宿主访问 `http://localhost:9997/v1`）
- 本地 Ollama（可选）: `http://localhost:11434/v1`

### Q: 如何查看 AI 服务日志？
A:
```bash
# 阿里云 API 无需查看日志
# 本地 Ollama
ollama list
curl http://localhost:11434/api/tags
```

### Q: 如何重置数据库？
A:
```powershell
docker compose down
docker volume rm RAG-ShanShi-starterre_mongo-data
docker compose up -d
```

## 系统要求

- Docker Desktop 20.10+
- Windows 10/11 (64位) 或 Linux/Mac
- 内存: 8GB+ (使用本地 AI 需要 16GB+)
- 磁盘: 20GB+ 可用空间
