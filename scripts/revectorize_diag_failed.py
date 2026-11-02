# -*- coding: utf-8 -*-
"""诊断 ingest 失败的 5 篇（按 ASCII 特征匹配，避免中文文件名在 shell 里转义出错）。
容器内运行: docker compose exec -T backend python /app/scripts/revectorize_diag_failed.py
"""
import os
import fitz

# (科目目录, 文件名 ASCII 特征)
targets = [
    ("专业课", "408-2020"),
    ("专业课", "834-2020"),
    ("专业课", "845-2019"),
    ("专业课", "960-2019"),
    ("英语", "2020"),
]
ROOT = "/data/kaoyan"

for cat, feat in targets:
    d = os.path.join(ROOT, cat)
    if not os.path.isdir(d):
        print(f"[MISSING DIR] {d}")
        continue
    matches = [f for f in os.listdir(d) if feat in f and f.lower().endswith(".pdf")]
    for f in matches:
        p = os.path.join(d, f)
        sz = os.path.getsize(p)
        try:
            doc = fitz.open(p)
            pages = doc.page_count
            tl = blank = imgs = 0
            for i in range(pages):
                t = doc[i].get_text()
                tl += len(t.strip())
                if len(t.strip()) < 20:
                    blank += 1
                imgs += len(doc[i].get_images())
            flag = "EMPTY-TEXT" if tl < 50 else "LARGE-TEXT"
            print(f"[{cat}/{f}]")
            print(f"  size={sz/1024/1024:.2f}MB pages={pages} text_chars={tl}({tl/1024:.0f}KB) blank={blank} imgs={imgs} -> {flag}")
            doc.close()
        except Exception as e:
            print(f"[{cat}/{f}] ERROR {type(e).__name__}: {e}")
