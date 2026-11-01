# 一键启动 AI 服务（Qwen3.5-Omni-Flash）

> 说明：当前默认部署为**对话 Agnes API（agnes-2.5-pro）+ 多模态阿里云 DashScope（qwen3.5-omni-flash）+ 本地 bge-m3 嵌入**。本文档为**可选**的本地 vLLM 部署方案（需 GPU），供离线/自托管场景使用。

## 方法 1：使用批处理文件（推荐）

双击运行项目根目录下的 `start_ai_service.bat` 文件。

脚本会自动：
1. 检查 Python 环境
2. 安装 vLLM（如果未安装）
3. 停止占用端口 8001 的现有进程
4. 启动 AI 服务

## 方法 2：手动启动

```powershell
# 1. 安装 vLLM（如果未安装）
pip install vllm

# 2. 启动 AI 服务
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.5-Omni-Flash --port 8001 --host 0.0.0.0 --dtype float16
```

## 启动后验证

```powershell
# 测试 API 是否可用
curl http://localhost:8001/v1/models

# 测试对话
curl -X POST http://localhost:8001/v1/chat/completions `
  -H "Content-Type: application/json" `
  -d "{\"model\":\"qwen3.5-omni-flash\",\"messages\":[{\"role\":\"user\",\"content\":\"你好\"}],\"max_tokens\":10}"
```

## 重启后端服务

启动 AI 服务后，重启后端服务以应用配置：

```powershell
docker compose restart backend
```

## 访问地址

- API 文档: http://localhost:8001/docs
- 健康检查: http://localhost:8001/health
- 模型列表: http://localhost:8001/v1/models
