@echo off
chcp 65001 >nul
title ZX-2026-0301 部署工具
echo.
echo ============================================================
echo   ZX-2026-0301 膳食规划系统部署工具
echo ============================================================
echo.

:: 检查 Docker
echo [1/5] 检查 Docker 环境...
docker --version >nul 2>&1
if errorlevel 1 (
    echo [错误] Docker 未安装
    echo 请安装 Docker Desktop: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)
echo [OK] Docker 已安装
docker info >nul 2>&1
if errorlevel 1 (
    echo [错误] Docker 服务未启动
    echo 请启动 Docker Desktop
    pause
    exit /b 1
)
echo [OK] Docker 服务运行中
echo.

:: 检查 AI 服务配置
echo [2/5] 检查 AI 服务配置...
if exist ".env" (
    findstr /C:"LLM_API_BASE=http://localhost:11434" .env >nul 2>&1
    if not errorlevel 1 (
        echo [OK] 使用本地 Ollama 服务
        ollama --version >nul 2>&1
        if errorlevel 1 (
            echo [警告] Ollama 未安装，将使用阿里云 API
            powershell -Command "(Get-Content '.env') -replace 'http://localhost:11434', 'https://dashscope.aliyuncs.com' | Set-Content '.env'"
        ) else (
            echo [OK] Ollama 已安装
        )
    ) else (
        echo [OK] 使用阿里云 DashScope API
    )
) else (
    echo [警告] 未找到 .env 文件，将使用默认配置
)
echo.

:: 构建 Docker 镜像
echo [3/5] 构建 Docker 镜像...
docker compose build backend frontend
if errorlevel 1 (
    echo [错误] 构建失败
    pause
    exit /b 1
)
echo [OK] 镜像构建完成
echo.

:: 启动服务
echo [4/5] 启动所有服务...
docker compose up -d
if errorlevel 1 (
    echo [错误] 服务启动失败
    pause
    exit /b 1
)
echo [OK] 服务启动成功
echo.

:: 等待服务就绪
echo [5/5] 等待服务就绪...
timeout /t 30 /nobreak >nul
echo [OK] 服务就绪
echo.

echo ============================================================
echo   部署完成！
echo ============================================================
echo.

:: 显示 AI 服务信息
findstr /C:"LLM_API_BASE=http://localhost:11434" .env >nul 2>&1
if not errorlevel 1 (
    echo   AI 服务：本地 Ollama (qwen2.5:7b)
    echo   AI 地址：http://localhost:11434
) else (
    echo   AI 服务：阿里云 DashScope API
    echo   AI 模型：qwen3-omni-flash
)
echo.
echo   前端地址:   http://localhost
echo   API 文档:   http://localhost:8000/docs
echo   健康检查:   http://localhost:8000/health
echo.
echo   管理员登录: admin / Admin@123
echo.
echo   常用命令:
echo     docker compose logs -f     查看日志
echo     docker compose down        停止服务
echo     docker compose restart     重启服务
echo     docker compose ps          查看状态
echo.
pause
