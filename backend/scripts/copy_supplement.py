"""把补充数据（数学/英语/计算机精选）复制到 data/kaoyan 对应科目目录。

宿主机执行（项目 backend/ 目录）：
    py -3.9 scripts/copy_supplement.py
幂等：同名文件覆盖。复制后跑 ingest 增量导入（file_path 去重，不动旧数据）。
"""
import json
import shutil
from pathlib import Path

SRC = Path(r"D:\录制\考研知识库数据\整理版")
DST = Path(__file__).resolve().parent.parent.parent / "data" / "kaoyan"
SEL = Path(__file__).resolve().parent / "cs_import_selection.json"

# 科目 -> (源目录, 是否全取)
FULL_COPY = {
    "数学": ("数学", True),
    "英语": ("英语", True),
}


def main():
    # 1. 数学 / 英语 全取
    for cat, (sub, _) in FULL_COPY.items():
        dest = DST / cat
        dest.mkdir(parents=True, exist_ok=True)
        n = 0
        for f in (SRC / sub).iterdir():
            if f.suffix.lower() in (".pdf", ".md", ".docx", ".doc", ".txt"):
                shutil.copy2(f, dest / f.name)
                n += 1
        print(f"[{cat}] 复制 {n} 份 → {dest}")

    # 2. 计算机：按精选清单复制到 专业课
    sel = json.loads(SEL.read_text(encoding="utf-8"))
    dest = DST / "专业课"
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    missing = []
    for name in sel["files"]:
        sp = SRC / "计算机" / name
        if sp.exists():
            shutil.copy2(sp, dest / name)
            n += 1
        else:
            missing.append(name)
    print(f"[专业课] 复制 {n} 份 → {dest}" + (f"（缺 {len(missing)}）" if missing else ""))

    # 汇总
    print("\n=== 各科目目录现文件数（复制后）===")
    for d in sorted(DST.iterdir()):
        if d.is_dir():
            print(f"  {d.name}: {len(list(d.iterdir()))} 个")


if __name__ == "__main__":
    main()
