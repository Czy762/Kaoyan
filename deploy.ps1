# ZX-2026-0301 一键部署脚本
# 用法: docker compose up -d

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  RAG-ShanShi 一键部署脚本" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查 Docker
Write-Host "[1/3] 检查 Docker 环境..." -ForegroundColor Yellow
try {
    $dockerVersion = docker --version
    Write-Host "  ✓ Docker 已安装: $dockerVersion" -ForegroundColor Green
} catch {
    Write-Host "  ✗ 未检测到 Docker，请先安装 Docker Desktop" -ForegroundColor Red
    Write-Host "  下载地址：https://www.docker.com/products/docker-desktop/" -ForegroundColor Yellow
    exit 1
}

# 检查 Docker 是否运行
Write-Host "[2/3] 检查 Docker 服务..." -ForegroundColor Yellow
try {
    docker info > $null 2>&1
    Write-Host "  ✓ Docker 服务运行中" -ForegroundColor Green
} catch {
    Write-Host "  ✗ Docker 服务未启动，请启动 Docker Desktop" -ForegroundColor Red
    exit 1
}

# 检查 .env 文件
Write-Host "[3/3] 检查配置文件..." -ForegroundColor Yellow
if (-not (Test-Path ".env")) {
    Write-Host "  ✗ 未找到 .env 文件，正在创建..." -ForegroundColor Red
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "  ✓ 已从 .env.example 创建 .env 文件" -ForegroundColor Green
        Write-Host "  ⚠ 请编辑 .env 文件配置您的 API 密钥" -ForegroundColor Yellow
    } else {
        Write-Host "  ✗ 未找到 .env.example 文件" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "  ✓ 找到 .env 文件" -ForegroundColor Green
}

Write-Host ""
Write-Host "开始部署所有服务..." -ForegroundColor Cyan
Write-Host ""

# 启动所有服务
docker compose up -d

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "  部署失败！" -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  部署成功！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  前端地址:   http://localhost" -ForegroundColor White
Write-Host "  API 文档:   http://localhost:8000/docs" -ForegroundColor White
Write-Host "  健康检查:   http://localhost:8000/health" -ForegroundColor White
Write-Host ""
Write-Host "  管理员登录: admin / Admin@123" -ForegroundColor Yellow
Write-Host ""
Write-Host "  常用命令:" -ForegroundColor Gray
Write-Host "    docker compose logs -f     查看日志" -ForegroundColor Gray
Write-Host "    docker compose down        停止服务" -ForegroundColor Gray
Write-Host "    docker compose restart     重启服务" -ForegroundColor Gray
Write-Host ""
Write-Host "  AI 服务说明:" -ForegroundColor Cyan
Write-Host "    本项目使用阿里云 DashScope API（云端）" -ForegroundColor White
Write-Host "    模型：qwen3-omni-flash（支持图片识别）" -ForegroundColor White
Write-Host "    无需本地启动 AI 服务，只需配置 API Key" -ForegroundColor White
Write-Host ""
