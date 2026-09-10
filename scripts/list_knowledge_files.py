"""列出考研知识库数据目录（data/kaoyan/）下的资料文件。"""
import json
import sys
from pathlib import Path

# 兼容容器与本地：backend/app 加入 sys.path
_APP_DIR = Path(__file__).resolve().parent.parent / "backend" / "app"
for _p in ("/app", str(_APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from services.knowledge_ingestor import GUIDE_DIR  # noqa: E402

def main():
    """扫描并显示资料文件"""
    if not GUIDE_DIR.exists():
        print(f"❌ 数据目录不存在: {GUIDE_DIR}")
        return 1

    files = sorted(GUIDE_DIR.rglob("*"))
    supported = {".pdf", ".docx", ".doc", ".txt", ".md", ".markdown"}
    matched = [f for f in files if f.suffix.lower() in supported]
    if not matched:
        print(f"❌ 目录中未找到资料文件: {GUIDE_DIR}")
        return 1

    print(f"📚 发现 {len(matched)} 个资料文件：")
    for f in matched:
        print(f"  - {f.name}")

    # 保存文件列表到 JSON
    output_file = Path(__file__).parent.parent / "knowledge_files.json"
    files_list = [str(f.relative_to(GUIDE_DIR.parent)) for f in matched]
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(files_list, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 文件列表已保存到: {output_file}")
    print(f"\n下一步：执行 python scripts/ingest_kaoyan_knowledge.py 批量入库")
    return 0

if __name__ == "__main__":
    sys.exit(main())
