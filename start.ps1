# ZX-2026-0301 个性化膳食规划 Agent 一键启动脚本
# 用法: ./start.ps1

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  ZX-2026-0301 膳食规划系统启动器" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查 Docker
Write-Host "[1/4] 检查 Docker 环境..." -ForegroundColor Yellow
try {
    $dockerVersion = docker --version
    Write-Host "  ✓ Docker 已安装: $dockerVersion" -ForegroundColor Green
} catch {
    Write-Host "  ✗ 未检测到 Docker，请先安装 Docker Desktop" -ForegroundColor Red
    exit 1
}

# 检查 Docker 是否运行
Write-Host "[2/4] 检查 Docker 服务..." -ForegroundColor Yellow
try {
    docker info > $null 2>&1
    Write-Host "  ✓ Docker 服务运行中" -ForegroundColor Green
} catch {
    Write-Host "  ✗ Docker 服务未启动，请启动 Docker Desktop" -ForegroundColor Red
    exit 1
}

# 进入项目目录
Set-Location $projectRoot

# 启动所有服务
Write-Host "[3/4] 启动所有服务 (docker compose up -d)..." -ForegroundColor Yellow
docker compose up -d

if ($LASTEXITCODE -ne 0) {
    Write-Host "  ✗ 服务启动失败" -ForegroundColor Red
    exit 1
}

# 等待服务健康
Write-Host "[4/4] 等待服务就绪..." -ForegroundColor Yellow
$timeout = 120
$elapsed = 0
while ($elapsed -lt $timeout) {
    $health = docker compose ps --format json 2>$null
    if ($health -match '"Health":"healthy"') {
        Write-Host "  ✓ 服务已就绪" -ForegroundColor Green
        break
    }
    Start-Sleep -Seconds 5
    $elapsed += 5
    Write-Host "  等待中... ($elapsed/$timeout 秒)" -ForegroundColor Gray
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  启动完成！" -ForegroundColor Green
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
