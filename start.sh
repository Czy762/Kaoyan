#!/bin/bash
# ZX-2026-0301 个性化膳食规划 Agent 一键启动脚本
# 用法: ./start.sh

set -e

echo "========================================"
echo "  ZX-2026-0301 膳食规划系统启动器"
echo "========================================"
echo ""

# 检查 Docker
echo "[1/4] 检查 Docker 环境..."
if ! command -v docker &> /dev/null; then
    echo "  ✗ 未检测到 Docker，请先安装 Docker"
    exit 1
fi
echo "  ✓ Docker 已安装"

# 检查 Docker 是否运行
echo "[2/4] 检查 Docker 服务..."
if ! docker info &> /dev/null; then
    echo "  ✗ Docker 服务未启动，请启动 Docker"
    exit 1
fi
echo "  ✓ Docker 服务运行中"

# 启动所有服务
echo "[3/4] 启动所有服务 (docker compose up -d --build)..."
echo "  这可能需要几分钟，请耐心等待..."
docker compose up -d --build

# 等待服务健康
echo "[4/4] 等待服务就绪..."
timeout=120
elapsed=0
while [ $elapsed -lt $timeout ]; do
    if docker compose ps 2>/dev/null | grep -q "healthy"; then
        echo "  ✓ 服务已就绪"
        break
    fi
    sleep 5
    elapsed=$((elapsed + 5))
    echo "  等待中... ($elapsed/$timeout 秒)"
done

echo ""
echo "========================================"
echo "  启动完成！"
echo "========================================"
echo ""
echo "  前端地址:   http://localhost"
echo "  API 文档:   http://localhost/docs"
echo "  健康检查:   http://localhost/api/health"
echo ""
echo "  管理员登录: admin / Admin@123"
echo ""
echo "  常用命令:"
echo "    docker compose logs -f     查看日志"
echo "    docker compose down        停止服务"
echo "    docker compose restart     重启服务"
echo ""
