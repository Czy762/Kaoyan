# -*- coding: utf-8 -*-
"""Step 3: 把「整理版」去敏数据同步进 data/kaoyan/（纯文件拷贝，不动 DB）。

规则：
  数学   : 整理版/数学 全量覆盖 -> data/kaoyan/数学（清掉该目录下不在源里的旧 pdf，保留 *.md）
  英语   : 整理版/英语 全量覆盖 -> data/kaoyan/英语（同上）
  专业课 : 按 cs_import_selection.json（83 篇）拷贝 -> data/kaoyan/专业课（清空该目录下旧 pdf，保留 *.md）
  政治   : 不动

源根目录: D:\\录制\\考研知识库数据\\整理版
目标根目录: <repo>\\data\\kaoyan

用法（宿主机 py）:
  py -3.9 scripts\\revectorize_sync_files.py            # dry-run，只打印
  py -3.9 scripts\\revectorize_sync_files.py --apply     # 实际执行
"""
import json
import shutil
import sys
from pathlib import Path

REPO = Path(r"D:\毕业设计\RAG-kaoyan-starter（re）")
SRC_ROOT = Path(r"D:\录制\考研知识库数据\整理版")
DST_ROOT = REPO / "data" / "kaoyan"
SELECTION = REPO / "backend" / "scripts" / "cs_import_selection.json"

APPLY = "--apply" in sys.argv


def list_pdfs(d: Path):
    return {p.name for p in d.iterdir() if p.suffix.lower() == ".pdf"}


def main() -> int:
    sel = json.load(open(SELECTION, encoding="utf-8"))
    major_selected = sel["files"]  # 83 篇

    src_math = SRC_ROOT / "数学"
    src_eng = SRC_ROOT / "英语"
    src_cs = SRC_ROOT / "计算机"
    dst_math = DST_ROOT / "数学"
    dst_eng = DST_ROOT / "英语"
    dst_major = DST_ROOT / "专业课"

    # 源侧校验
    math_files = sorted(list_pdfs(src_math))
    eng_files = sorted(list_pdfs(src_eng))
    print(f"[源] 数学 {len(math_files)} 篇 / 英语 {len(eng_files)} 篇 / 专业课清单 {len(major_selected)} 篇")

    # 校验 83 篇都在 整理版/计算机 里
    cs_available = list_pdfs(src_cs)
    missing = [f for f in major_selected if f not in cs_available]
    if missing:
        print(f"!!! 清单里有 {len(missing)} 篇在源目录缺失: {missing[:5]} ...")
        return 2

    plan = []  # (action, src_or_none, dst)

    def rm_old_pdfs_not_in(dst_dir: Path, keep: set):
        for name in sorted(list_pdfs(dst_dir)):
            if name not in keep:
                plan.append(("DELETE", None, dst_dir / name))

    def copy_into(src_dir: Path, dst_dir: Path, keep: set):
        for name in sorted(keep):
            plan.append(("COPY", src_dir / name, dst_dir / name))

    # 数学 / 英语：保留 md，pdf 全量按源覆盖
    keep_math = set(math_files)
    rm_old_pdfs_not_in(dst_math, keep_math)
    copy_into(src_math, dst_math, keep_math)

    keep_eng = set(eng_files)
    rm_old_pdfs_not_in(dst_eng, keep_eng)
    copy_into(src_eng, dst_eng, keep_eng)

    # 专业课：pdf 全清空（保留 md），再拷入 83 篇
    rm_old_pdfs_not_in(dst_major, set())  # keep=空 -> 删全部旧 pdf
    copy_into(src_cs, dst_major, set(major_selected))

    n_del = sum(1 for a in plan if a[0] == "DELETE")
    n_cpy = sum(1 for a in plan if a[0] == "COPY")
    print(f"\n计划: 删除 {n_del} 个旧 pdf, 拷入 {n_cpy} 个, 保留全部 *.md")
    print("=== 将被删除 ===")
    for a, _, dst in plan:
        if a == "DELETE":
            print(f"  DEL {dst}")
    print("=== 将被拷入（前 20 / 共 %d）===" % n_cpy)
    i = 0
    for a, src, dst in plan:
        if a == "COPY":
            print(f"  CP  {src.name} -> {dst.parent.name}")
            i += 1
            if i >= 20:
                break

    if not APPLY:
        print("\n[dry-run] 未执行。加 --apply 运行。")
        return 0

    # 实际执行
    done_del = done_cpy = 0
    for action, src, dst in plan:
        if action == "DELETE":
            dst.unlink(missing_ok=False)
            done_del += 1
        else:
            shutil.copy2(src, dst)
            done_cpy += 1
    print(f"\n[apply] 完成: 删除 {done_del} / 拷入 {done_cpy}")
    # 目标目录现状
    for label, d in (("数学", dst_math), ("英语", dst_eng), ("专业课", dst_major)):
        pdfs = list_pdfs(d)
        mds = [p.name for p in d.iterdir() if p.suffix.lower() == ".md"]
        print(f"  {label}: {len(pdfs)} pdf + {len(mds)} md {mds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
