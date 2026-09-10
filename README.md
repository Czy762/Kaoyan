# RAG-Kaoyan 考研学习助手（毕设改造中）

> 由 RAG-ShanShi 个性化膳食规划系统改造而来，技术架构整体复用：
> FastAPI + Vue 3 + MongoDB + Milvus + 多智能体 RAG。
> 当前进度：**阶段 1（数据层）** 已完成。

## 考研数据导入（阶段 1）

把你的考研资料放进 `data/kaoyan/<科目>/`（支持 PDF / Word / TXT / Markdown），然后在 backend 容器内执行：

```powershell
docker compose exec backend python /app/scripts/ingest_kaoyan_knowledge.py
```

- 科目目录名会自动归一化为知识库分类：`考研政治/思修` → 政治，`考研英语` → 英语，`考研数学/高数/线代/概率` → 数学，`408/计算机` → 专业课，其它目录名直接作为分类
- 文档写入 MongoDB（knowledge_documents），向量写入 Milvus（knowledge_embeddings），重复执行同文件自动跳过
- 也可以直接在管理后台「知识库」页面上传，上传时可指定科目分类
- 本地运行：`KAOYAN_DATA_DIR=<你的资料目录> python scripts/ingest_kaoyan_knowledge.py`

## 系统简介

基于 RAG（检索增强生成）的 AI 膳食规划系统，支持图片识别、对话交互和个性化饮食方案生成。

## 一键部署

### Windows PowerShell
```powershell
# 方式 1：使用部署脚本（推荐）
.\deploy.ps1

# 方式 2：直接使用 Docker Compose
docker compose up -d
```

### macOS/Linux
```bash
# 方式 1：使用部署脚本
chmod +x deploy.sh
./deploy.sh

# 方式 2：直接使用 Docker Compose
docker compose up -d
```

## 访问地址

- **前端**: http://localhost
- **API 文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health

## 登录凭证

- **管理员**: admin / Admin@123

## AI 服务说明

本项目使用**阿里云 DashScope API**（云端服务），无需本地部署 AI 模型：

- **模型**: qwen3-omni-flash
- **能力**: 支持文本对话和图片识别（多模态）
- **配置**: 在 `.env` 文件中配置 API Key

### API 配置

编辑 `.env` 文件，确保以下配置正确：

```env
# 阿里云 DashScope API
OPENAI_API_KEY=your-api-key
LLM_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MAIN_MODEL=qwen3-omni-flash

# 多模态配置
MULTIMODAL_API_KEY=your-api-key
MULTIMODAL_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
MULTIMODAL_MODEL=qwen3-omni-flash

# 嵌入模型
EMBEDDING_API_KEY=your-api-key
EMBEDDING_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
EMBEDDING_MODEL=BAAI/bge-m3
```

## 常用命令

```bash
# 查看运行中的服务
docker compose ps

# 查看实时日志
docker compose logs -f

# 重启所有服务
docker compose restart

# 停止所有服务
docker compose down

# 停止并删除数据卷（谨慎使用）
docker compose down -v
```

## 系统架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│   Backend   │────▶│   MongoDB   │
│  (Nginx)    │     │  (FastAPI)  │     │  (Replica)  │
└─────────────┘     └─────────────┘     └─────────────┘
                            │
                            ├────▶     Redis
                            │
                            ├────▶   Milvus (向量检索)
                            │
                            ├────▶  DashScope API
                            │      (AI 服务)
                            │
                            └────▶    MinIO (文件存储)
```

## 技术栈

- **前端**: Vue 3 + Element Plus
- **后端**: FastAPI + Python 3.11
- **数据库**: MongoDB (主数据库) + Redis (缓存)
- **向量数据库**: Milvus (相似性检索)
- **文件存储**: MinIO (对象存储)
- **AI 服务**: 阿里云 DashScope (qwen3-omni-flash)

## 项目结构

```
RAG-ShanShi-starter（re）/
├── backend/               # 后端应用
│   ├── app/
│   │   ├── routers/      # API 路由
│   │   ├── multimodal/   # 多模态 AI
│   │   └── ...
│   └── requirements.txt  # Python 依赖
├── frontend/             # 前端应用
│   ├── src/
│   └── package.json
├── nginx/               # Nginx 配置
├── docker-compose.yml    # Docker 编排
├── Dockerfile.backend    # 后端 Docker 镜像
├── Dockerfile.frontend   # 前端 Docker 镜像
├── .env                  # 环境变量
├── deploy.ps1           # Windows 部署脚本
└── README.md            # 本文件
```

## 故障排查

### 问题 1：服务启动失败
```bash
# 查看详细日志
docker compose logs backend
docker compose logs frontend

# 重启服务
docker compose restart backend
```

### 问题 2：MongoDB 连接失败
```bash
# 检查副本集状态
docker exec -it shanshi-mongodb mongosh --eval "rs.status()"
```

### 问题 3：AI 服务不可用
- 检查 `.env` 文件中的 API Key 是否正确
- 检查网络连接是否正常
- 查看后端日志：`docker compose logs backend`

## 开发模式

如需本地开发调试，可单独启动后端：

```bash
# 进入后端目录
cd backend

# 安装依赖
pip install -r app/requirements.txt

# 启动开发服务器
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 许可证

MIT License
