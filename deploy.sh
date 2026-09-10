# ZX-2026-0301 一键部署脚本
# 用法: ./deploy.sh

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "========================================"
echo "  ZX-2026-0301 膳食规划系统部署工具"
echo "========================================"
echo ""

# 检查 Docker
echo "[1/5] 检查 Docker 环境..."
if ! command -v docker &> /dev/null; then
    echo "  ✗ Docker 未安装，请先安装 Docker"
    exit 1
fi
echo "  ✓ Docker 已安装: $(docker --version)"

if ! docker info &> /dev/null; then
    echo "  ✗ Docker 服务未启动"
    exit 1
fi
echo "  ✓ Docker 服务运行中"
echo ""

# 检查 AI 服务配置
echo "[2/5] 检查 AI 服务配置..."
if [ -f "$PROJECT_ROOT/.env" ]; then
    if grep -q "LLM_API_BASE=http://localhost:11434" "$PROJECT_ROOT/.env"; then
        echo "  ✓ 使用本地 Ollama 服务"
        if ! command -v ollama &> /dev/null; then
            echo "  ⚠ Ollama 未安装，将使用阿里云 API"
            sed -i 's|LLM_API_BASE=http://localhost:11434/v1|LLM_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1|g' "$PROJECT_ROOT/.env"
            sed -i 's|MULTIMODAL_API_BASE=http://localhost:11434/v1|MULTIMODAL_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1|g' "$PROJECT_ROOT/.env"
        else
            echo "  ✓ Ollama 已安装"
        fi
    else
        echo "  ✓ 使用阿里云 DashScope API"
    fi
else
    echo "  ⚠ 未找到 .env 文件，将使用默认配置"
fi
echo ""

# 构建和启动服务
echo "[3/5] 构建 Docker 镜像..."
cd "$PROJECT_ROOT"
docker compose build backend frontend

echo ""
echo "[4/5] 启动所有服务..."
docker compose up -d
echo "  ✓ 服务启动成功"
echo ""

# 等待服务就绪
echo "[5/5] 等待服务就绪..."
timeout=120
elapsed=0
while [ $elapsed -lt $timeout ]; do
    if docker compose ps | grep -q "healthy"; then
        echo "  ✓ 服务已就绪"
        break
    fi
    sleep 5
    elapsed=$((elapsed + 5))
    echo "  等待中... ($elapsed/$timeout 秒)"
done

echo ""
echo "========================================"
echo "  部署完成！"
echo "========================================"
echo ""

# 显示 AI 服务信息
if grep -q "LLM_API_BASE=http://localhost:11434" "$PROJECT_ROOT/.env" 2>/dev/null; then
    echo "  AI 服务：本地 Ollama (qwen2.5:7b)"
    echo "  AI 地址：http://localhost:11434"
else
    echo "  AI 服务：阿里云 DashScope API"
    echo "  AI 模型：qwen3-omni-flash"
fi
echo ""
echo "  前端地址:   http://localhost"
echo "  API 文档:   http://localhost:8000/docs"
echo "  健康检查:   http://localhost:8000/health"
echo ""
echo "  管理员登录: admin / Admin@123"
echo ""
echo "  常用命令:"
echo "    docker compose logs -f     查看日志"
echo "    docker compose down        停止服务"
echo "    docker compose restart     重启服务"
echo "    docker compose ps          查看状态"
echo ""
