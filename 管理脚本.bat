@echo off
chcp 65001 >nul
echo ========================================
echo 膳食系统管理脚本
echo ========================================
echo.

cd /d "%~dp0RAG-ShanShi-starter（re）"

echo [1] 启动所有服务
echo [2] 停止所有服务
echo [3] 查看服务状态
echo [4] 查看后端日志
echo [5] 重置管理员密码
echo [6] 导入 PDF 知识库
echo [7] 重新构建镜像
echo [0] 退出
echo.

set /p choice=请选择操作:

if "%choice%"=="1" (
    echo 启动服务...
    docker-compose up -d
) else if "%choice%"=="2" (
    echo 停止服务...
    docker-compose down
) else if "%choice%"=="3" (
    echo 服务状态:
    docker-compose ps
) else if "%choice%"=="4" (
    echo 后端日志（按 Ctrl+C 退出）:
    docker-compose logs -f backend
) else if "%choice%"=="5" (
    echo 重置管理员密码...
    docker cp scripts\reset_admin.js shanshi-mongodb:/tmp/reset_admin.js
    docker exec shanshi-mongodb mongosh --file /tmp/reset_admin.js
    echo 完成！管理员账号: admin / Admin@123
) else if "%choice%"=="6" (
    echo 导入 PDF 知识库...
    echo 请确保已安装 pymupdf 和 jieba
    docker exec shanshi-backend pip install pymupdf jieba 2>nul
    echo 复制指南目录到容器...
    docker cp "..\卫健委发布的营养指南" shanshi-backend:/tmp/guides
    echo 复制入库脚本到容器...
    docker cp scripts\ingest_knowledge.py shanshi-backend:/tmp/ingest_knowledge.py
    echo 执行入库...
    docker exec shanshi-backend python /tmp/ingest_knowledge.py
) else if "%choice%"=="7" (
    echo 重新构建镜像...
    docker-compose build backend frontend
    docker-compose up -d
) else if "%choice%"=="0" (
    exit
)

echo.
pause
