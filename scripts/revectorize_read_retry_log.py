# -*- coding: utf-8 -*-
"""读 retry 日志：成功/跳过/失败明细 + 是否还有失败。"""
import re

text = open("/tmp/ingest_retry.log", encoding="utf-8", errors="replace").read()
ok = len(re.findall(r"导入成功|✓ .* ->", text))
fail_lines = [l for l in text.splitlines() if "导入失败" in l]
done = [l for l in text.splitlines() if "导入完成" in l]
print("成功行:", ok)
print("失败明细:")
for l in fail_lines:
    print("  ", l)
print("完成统计:", done[-1] if done else "（还没结束）")
