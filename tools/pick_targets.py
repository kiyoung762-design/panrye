#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""검색 후보에서 카테고리별로 고르게 수집 대상(targets.json)을 뽑는다."""
import json
import os
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
PER_CAT = int(os.environ.get("PER_CAT", "32"))

out = []
for key in ["criminal", "civil", "build", "estate", "labor", "traffic", "family", "admin"]:
    p = os.path.join(RAW, f"search_{key}.json")
    rows = json.load(open(p, encoding="utf-8"))
    by_q = OrderedDict()
    for r in rows:
        by_q.setdefault(r.get("query", ""), []).append(r)
    picked, seen = [], set()
    i = 0
    while len(picked) < PER_CAT:
        added = False
        for q, lst in by_q.items():
            if i < len(lst):
                r = lst[i]
                if r["seq"] not in seen:
                    seen.add(r["seq"])
                    picked.append(r)
                    added = True
                if len(picked) >= PER_CAT:
                    break
        if not added:
            break
        i += 1
    for r in picked:
        out.append({"category": key, "seq": r["seq"]})
    print(key, len(picked))

json.dump(out, open(os.path.join(RAW, "targets.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("total", len(out))
