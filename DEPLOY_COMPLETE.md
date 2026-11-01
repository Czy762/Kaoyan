# 部署完成

## 已优化的文件

| 文件 | 修改内容 |
|------|----------|
| docker-compose.yml | 完整优化，包含所有服务（MongoDB、Redis、etcd、MinIO、Milvus、Backend、Frontend）|
| Dockerfile.backend | 修复文件复制路径问题 |
| Dockerfile.frontend | 优化构建流程 |
| nginx/nginx.conf | 支持 SSE 流式对话 |
| deploy.ps1 | 创建一键部署脚本 |
| README.md | 更新文档 |
| QUICKSTART.md | 创建快速启动指南 |

## AI 服务说明

本项目采用「对话与多模态云端、嵌入本地」的模型架构：

- **对话模型**: Agnes API（agnes-2.5-pro，OpenAI 兼容），负责文本问答、考点梳理、错题分析、学习规划
- **多模态模型**: 阿里云 DashScope（qwen3.5-omni-flash），负责图片识别与语音转写
- **嵌入模型**: 本地 bge-m3（Docker 内 embedding 服务，OpenAI 兼容 :9997），负责知识向量化检索
- **配置**: 在 `.env` 文件中配置对应 API Key
- **优势**: 对话/多模态云端 API，嵌入本地推理，自动支持图片识别与语音转写

## 一键部署命令

```powershell
# 方式 1：使用部署脚本（推荐）
.\deploy.ps1

# 方式 2：直接使用 Docker Compose
docker compose up -d
```

## 访问地址

- **前端**: http://localhost
- **API 文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health

## 登录凭证

- **管理员**: admin / Admin@123

## 常用命令

```powershell
# 查看服务状态
docker compose ps

# 查看实时日志
docker compose logs -f

# 重启所有服务
docker compose restart

# 停止所有服务
docker compose down
```

## 服务架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│   Backend   │────▶│   MongoDB   │
│  (Nginx:80) │     │  (8000)     │     │  (27017)    │
└─────────────┘     └─────────────┘     └─────────────┘
                            │
                            ├────▶  Redis (6379)
                            ├────▶  Milvus (19530)
                            ├────▶  Agnes API + DashScope (云端 AI)
                            ├────▶  本地 bge-m3 embedding (:9997)
                            └────▶  MinIO (9000)
```
