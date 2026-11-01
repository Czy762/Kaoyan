import csv, json
from collections import defaultdict
from pathlib import Path
rows = list(csv.DictReader(open(Path(__file__).resolve().parent.parent / "tests/phase3/results/precision_per_query.csv", encoding="utf-8-sig")))
seen = {r['qid']: r for r in rows if r['top_k'] == '5'}
by = defaultdict(list)
for qid, r in seen.items():
    by[r['category']].append(r)
def m(v):
    v = [float(x) for x in v]
    return sum(v) / len(v) if v else 0.0
print('category   n   MRR@5  Recall@5  nDCG@5')
out = []
for cat in ['政治', '数学', '英语', '专业课']:
    rs = by[cat]
    row = [cat, len(rs), round(m([r['mrr'] for r in rs]), 3), round(m([r['recall'] for r in rs]), 3), round(m([r['ndcg'] for r in rs]), 3)]
    print(f"{cat:6}  {len(rs):3d}   {row[2]:.3f}   {row[3]:.3f}   {row[4]:.3f}")
    out.append(row)
json.dump(out, open(Path(__file__).resolve().parent.parent / "tests/phase3/results/precision_by_category.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('>>> precision_by_category.json written')
