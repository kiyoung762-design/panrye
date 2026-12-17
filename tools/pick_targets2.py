#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""추가 수집 대상(targets2.json): 카테고리별로 아직 안 받은 후보를 더 뽑는다."""
import json
import os
import sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")

want = {"estate": 34, "labor": 34, "family": 34, "traffic": 34, "admin": 34,
        "build": 16, "civil": 10, "criminal": 12}

known = {r["seq"] for r in json.load(open(os.path.join(RAW, "targets.json"), encoding="utf-8"))}
have = {os.path.basename(p)[5:-5] for p in
        [os.path.join(RAW, f) for f in os.listdir(RAW) if f.startswith("prec_")]}

out = []
for key, n in want.items():
    rows = json.load(open(os.path.join(RAW, f"search_{key}.json"), encoding="utf-8"))
    by_q = OrderedDict()
    for r in rows:
        by_q.setdefault(r.get("query", ""), []).append(r)
    picked, seen, i = [], set(), 0
    maxlen = max((len(l) for l in by_q.values()), default=0)
    while len(picked) < n and i < maxlen:
        for q, lst in by_q.items():
            if i < len(lst):
                r = lst[i]
                if r["seq"] not in known and r["seq"] not in have and r["seq"] not in seen:
                    seen.add(r["seq"])
                    picked.append(r)
                if len(picked) >= n:
                    break
        i += 1
    for r in picked:
        out.append({"category": key, "seq": r["seq"]})
    print(key, len(picked))

json.dump(out, open(os.path.join(RAW, "targets2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("total", len(out))
