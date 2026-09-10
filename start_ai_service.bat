@echo off
chcp 65001 >nul
title Qwen3.5-Omni-Flash AI 服务启动器
echo.
echo ============================================================
echo   Qwen3.5-Omni-Flash AI 服务启动器
echo ============================================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] Python 未安装，请先安装 Python 3.10+
    echo 下载地址：https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [1/3] Python 环境检查通过
echo.

:: 检查 vLLM
python -c "import vllm" >nul 2>&1
if errorlevel 1 (
    echo [2/3] vLLM 未安装，正在安装...
    pip install vllm -q
    if errorlevel 1 (
        echo [错误] vLLM 安装失败
        pause
        exit /b 1
    )
    echo     vLLM 安装完成
) else (
    echo [2/3] vLLM 已安装
)
echo.

:: 检查端口
netstat -ano | findstr ":8001" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [警告] 端口 8001 已被占用
    echo        正在停止现有服务...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8001" ^| findstr "LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
    )
    timeout /t 2 /nobreak >nul
)
echo [3/3] 端口 8001 就绪
echo.
echo ============================================================
echo   正在启动 AI 服务...
echo   模型：Qwen/Qwen3.5-Omni-Flash
echo   端口：8001
echo.
echo   注意：首次启动需要下载模型（约 10GB），请耐心等待...
echo ============================================================
echo.

:: 启动服务
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.5-Omni-Flash --port 8001 --host 0.0.0.0 --dtype float16

echo.
echo AI 服务已停止
pause
