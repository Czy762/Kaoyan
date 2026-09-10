"""AI Service Launcher - 启动 qwen3.5-omni-flash 服务"""
import subprocess
import sys
import os
import time
import signal
import socket
import platform

def is_port_in_use(port):
    """检查端口是否被占用"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def start_vllm_service():
    """使用 vLLM 启动 qwen3.5-omni-flash 服务"""
    print("=" * 60)
    print("  Qwen3.5-Omni-Flash AI 服务启动器")
    print("=" * 60)
    print()
    
    # 检查 Python
    print("[1/4] 检查 Python 环境...")
    try:
        subprocess.run([sys.executable, "--version"], check=True, capture_output=True)
        print(f"  ✓ Python 已安装: {subprocess.run([sys.executable, '--version'], capture_output=True, text=True).stdout.strip()}")
    except subprocess.CalledProcessError:
        print("  ✗ Python 未安装，请先安装 Python 3.10+")
        return False
    print()
    
    # 检查 vLLM
    print("[2/4] 检查 vLLM...")
    try:
        result = subprocess.run([sys.executable, "-c", "import vllm; print(vllm.__version__)"], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print(f"  ✓ vLLM 已安装: {result.stdout.strip()}")
        else:
            print("  ✗ vLLM 未安装，正在安装...")
            subprocess.run([sys.executable, "-m", "pip", "install", "vllm", "-q"], check=True)
            print("  ✓ vLLM 安装完成")
    except subprocess.CalledProcessError as e:
        print(f"  ✗ 检查失败: {e}")
        print("  正在安装 vLLM...")
        subprocess.run([sys.executable, "-m", "pip", "install", "vllm", "-q"], check=True)
        print("  ✓ vLLM 安装完成")
    print()
    
    # 检查端口
    print("[3/4] 检查端口 8001...")
    if is_port_in_use(8001):
        print("  ⚠ 端口 8001 已被占用")
        response = input("  是否停止现有服务并重启？(y/N): ")
        if response.lower() == 'y':
            # 查找并停止占用端口的进程
            if platform.system() == "Windows":
                result = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
                for line in result.stdout.split('\n'):
                    if ':8001' in line and 'LISTENING' in line:
                        pid = line.split()[-1]
                        print(f"  停止进程 PID: {pid}")
                        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
                        time.sleep(1)
                        break
            else:
                subprocess.run(["pkill", "-f", ":8001"], capture_output=True)
                time.sleep(1)
    else:
        print("  ✓ 端口 8001 可用")
    print()
    
    # 启动服务
    print("[4/4] 启动 AI 服务...")
    print("  模型: qwen3.5-omni-flash")
    print("  端口: 8001")
    print("  注意: 首次启动需要下载模型，请耐心等待...")
    print()
    
    # 构建启动命令
    cmd = [
        sys.executable, "-m", "vllm.entrypoints.openai.api_server",
        "--model", "Qwen/Qwen3.5-Omni-Flash",
        "--port", "8001",
        "--host", "0.0.0.0",
        "--dtype", "float16",
    ]
    
    try:
        print("  执行命令:")
        print(f"  {' '.join(cmd)}")
        print()
        print("  服务启动中...")
        print()
        
        # 启动进程
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        # 等待服务启动
        print("  等待服务就绪...")
        for i in range(60):  # 最多等待 60 秒
            time.sleep(1)
            if not process.poll() is None:
                # 进程已退出
                stderr = process.stderr.read(500).decode('utf-8', errors='ignore')
                print(f"  ✗ 服务已退出: {stderr[:200]}")
                return False
            
            if is_port_in_use(8001):
                # 尝试访问服务
                try:
                    import httpx
                    with httpx.Client(timeout=5) as client:
                        r = client.get("http://localhost:8001/v1/models")
                        if r.status_code == 200:
                            print(f"  ✓ AI 服务已启动 (端口 8001)")
                            print(f"  ✓ 模型列表: {r.text[:200]}")
                            print()
                            print("=" * 60)
                            print("  AI 服务启动成功！")
                            print("=" * 60)
                            print()
                            print("  访问地址:")
                            print("    - API 文档: http://localhost:8001/docs")
                            print("    - 健康检查: http://localhost:8001/health")
                            print("    - 模型列表: http://localhost:8001/v1/models")
                            print()
                            print("  按 Ctrl+C 停止服务")
                            print()
                            
                            # 保持进程运行
                            process.wait()
                            break
                except Exception:
                    pass
            
            print(f"  等待中... ({i+1}/60 秒)")
        
        return True
        
    except KeyboardInterrupt:
        print()
        print("  用户中断，正在停止服务...")
        process.terminate()
        process.wait()
        print("  ✓ 服务已停止")
        return True
    except Exception as e:
        print(f"  ✗ 启动失败: {e}")
        process.terminate()
        return False

if __name__ == "__main__":
    success = start_vllm_service()
    sys.exit(0 if success else 1)
