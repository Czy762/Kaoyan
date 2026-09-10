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

本项目使用**阿里云 DashScope API**，无需本地运行 AI 服务：
- 模型：qwen3-omni-flash（支持图片识别）
- 配置：在 `.env` 文件中设置 API Key
- 优势：无需 GPU，云端 API 调用，开箱即用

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
