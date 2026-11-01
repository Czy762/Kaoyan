# RAG-ShanShi 快速部署指南

## 一键部署

### 方式 1：使用 PowerShell 脚本（推荐）
```powershell
.\deploy.ps1
```

### 方式 2：直接使用 Docker Compose
```powershell
docker compose up -d
```

## 访问系统

- **前端**: http://localhost
- **API 文档**: http://localhost:8000/docs
- **管理员**: admin / Admin@123

## AI 服务说明

本项目采用「对话与多模态云端、嵌入本地」的模型架构：
- 对话模型：Agnes API（agnes-2.5-pro，OpenAI 兼容），负责文本问答、考点梳理、错题分析、学习规划
- 多模态模型：阿里云 DashScope（qwen3.5-omni-flash），负责图片识别与语音转写
- 嵌入模型：本地 bge-m3（Docker 内 embedding 服务，OpenAI 兼容 :9997），负责知识向量化检索
- 配置：在 `.env` 文件中设置对应 API Key
- 优势：对话/多模态云端 API，嵌入本地推理，开箱即用

## 常用命令

```powershell
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f

# 重启服务
docker compose restart

# 停止服务
docker compose down
```

## 故障排查

1. **Docker 未启动**: 打开 Docker Desktop
2. **API 报错**: 检查 `.env` 文件中的 API Key
3. **端口冲突**: 修改 docker-compose.yml 中的端口映射

## 系统要求

- Docker Desktop 已安装并运行
- 至少 4GB 内存
- 至少 10GB 磁盘空间
