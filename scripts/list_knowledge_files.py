"""卫健委营养指南 PDF 知识库入库脚本（简化版）"""
import json
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent / "RAG-ShanShi-starter（re）" / "backend"))

from app.services.knowledge_ingestor import GUIDE_DIR

def main():
    """扫描并显示 PDF 文件"""
    if not GUIDE_DIR.exists():
        print(f"❌ 指南目录不存在: {GUIDE_DIR}")
        return 1
    
    pdf_files = sorted(GUIDE_DIR.rglob("*.pdf"))
    if not pdf_files:
        print(f"❌ 指南目录中未找到 PDF 文件: {GUIDE_DIR}")
        return 1
    
    print(f"📚 发现 {len(pdf_files)} 个 PDF 文件：")
    for f in pdf_files:
        print(f"  - {f.name}")
    
    # 保存文件列表到 JSON
    output_file = Path(__file__).parent.parent / "knowledge_files.json"
    files_list = [str(f.relative_to(GUIDE_DIR.parent)) for f in pdf_files]
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(files_list, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ 文件列表已保存到: {output_file}")
    print(f"\n下一步：在 Docker 容器中执行入库脚本")
    return 0

if __name__ == "__main__":
    sys.exit(main())
