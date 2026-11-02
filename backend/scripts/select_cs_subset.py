"""生成计算机科目精选导入清单（确定性、可复现）。

规则：
  1. 所有 408- 全国真题全取（约 15 份）
  2. 其余按「院校」分组，组内按科目代码再分组，每组取年份最近的 3 份
  3. 总数封顶 75 份（超出部分按「名校优先 + 组内最早已覆盖」裁剪）

产出：backend/scripts/cs_import_selection.json
"""
import json
import os
import re
from pathlib import Path

CS_DIR = Path(r"D:\录制\考研知识库数据\整理版\计算机")
OUT = Path(__file__).resolve().parent / "cs_import_selection.json"

# 名校优先列表（裁剪时优先保留）
ELITE = [
    "清华大学", "北京大学", "中国人民大学", "复旦大学", "浙江大学",
    "上海交通大学", "南京大学", "哈尔滨工业大学", "西安交通大学",
    "武汉大学", "华中科技大学", "天津大学", "北京航空航天大学",
    "东南大学", "北京理工大学", "电子科技大学", "中国科学技术大学",
]


def year_of(name: str) -> int:
    """取文件名中出现的最大年份作为该卷的「年份」，无年份记 0。"""
    ys = re.findall(r"(19|20)(\d{2})", name)
    return max(int(a + b) for a, b in ys) if ys else 0


def school_of(name: str) -> str:
    """院校 = 第一个 '-' 之前的部分（408 真题归入 '408全国'）。"""
    if name.startswith("408"):
        return "408全国"
    return name.split("-")[0]


def code_of(name: str) -> str:
    if name.startswith("408"):
        return "408"
    m = re.match(r"^[^-]+-(\d{3,4})", name)
    return m.group(1) if m else "mixed"


def main():
    files = sorted(f.name for f in CS_DIR.iterdir() if f.suffix.lower() == ".pdf")
    print(f"总文件数: {len(files)}")

    # 1. 408 全国卷只保留年份 >= MIN_408_YEAR（时间越近越好，砍掉过早的真题）
    MIN_408_YEAR = int(os.environ.get("MIN_408_YEAR", "2015"))
    sel_408 = [n for n in files if n.startswith("408") and year_of(n) >= MIN_408_YEAR]
    print(f"408 全国真题 (>= {MIN_408_YEAR}): {len(sel_408)} 份")

    # 2. 按 院校 -> 科目代码 -> [文件按年份倒序]
    groups: dict[str, dict[str, list[tuple[int, str]]]] = {}
    for n in files:
        if n.startswith("408"):
            continue
        s, c = school_of(n), code_of(n)
        groups.setdefault(s, {}).setdefault(c, []).append((year_of(n), n))

    picked: list[str] = []
    all_school_files = 0
    for s in sorted(groups):
        for c in sorted(groups[s], key=code_of):
            entries = sorted(groups[s][c], key=lambda x: (-x[0], x[1]))  # 年份新在前
            top3 = [e[1] for e in entries[:3]]
            picked.extend(top3)
            all_school_files += len(top3)
    print(f"院校文件（每校每科目取最近3份）: {all_school_files} 份, 覆盖院校 {len(groups)} 所")

    # 3. 封顶 75：优先保留名校，其余按 (名校 > 非名校, 年份新) 裁剪
    CAP = 75
    if len(picked) > CAP:
        elite_files = [n for n in picked if school_of(n) in ELITE]
        other_files = [n for n in picked if school_of(n) not in ELITE]
        other_files.sort(key=lambda n: -year_of(n))
        keep = elite_files + other_files
        keep.sort(key=lambda n: (school_of(n) not in ELITE, -year_of(n)))
        trimmed = keep[:CAP]
        dropped = [n for n in picked if n not in set(trimmed)]
        print(f"超过封顶 {CAP}，裁剪 {len(dropped)} 份（保留名校 {len([n for n in trimmed if school_of(n) in ELITE])}）")
    else:
        trimmed = picked
        dropped = []

    final = sorted(sel_408 + trimmed)
    manifest = {
        "source_dir": str(CS_DIR),
        "rule": "408全取 + 每校每科目代码最近3份 + 名校优先, 封顶75",
        "count_408": len(sel_408),
        "count_school": len(trimmed),
        "files": final,
        "dropped_sample": dropped[:10],
    }
    OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n>>> 最终选中 {len(final)} 份（408: {len(sel_408)} + 院校: {len(trimmed)}），写入 {OUT}")
    by_school: dict[str, int] = {}
    for n in final:
        by_school[school_of(n)] = by_school.get(school_of(n), 0) + 1
    print("按院校分布 Top15:")
    for s, n in sorted(by_school.items(), key=lambda x: -x[1])[:15]:
        print(f"  {s}: {n}")


if __name__ == "__main__":
    main()
