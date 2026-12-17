#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""1심·2심 사건(가합·가단·구합·고단·드단·므·스 등) 위주로 추가 수집 대상을 고른다."""
import json
import os
import re
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
pat = re.compile(r"\[[^\]]*?(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.)\s*(?:선고|자)?\s*([0-9가-힣]+)\s*(?:판결|결정)\]")
WANT_PFX = {"가합", "가단", "가소", "구합", "고단", "고합", "드단", "드합", "므", "스", "르", "나", "노"}
want = {"family": 22, "estate": 14, "labor": 14, "traffic": 12, "build": 10,
        "admin": 12, "civil": 10, "criminal": 12}

known = set()
for f in ("targets.json", "targets2.json"):
    p = os.path.join(RAW, f)
    if os.path.exists(p):
        known |= {r["seq"] for r in json.load(open(p, encoding="utf-8"))}
have = {f[5:-5] for f in os.listdir(RAW) if f.startswith("prec_")}

out = []
for key, n in want.items():
    rows = json.load(open(os.path.join(RAW, f"search_{key}.json"), encoding="utf-8"))
    by_q = OrderedDict()
    for r in rows:
        m = pat.search(r["title"])
        if not m:
            continue
        no = m.group(2)
        mm = re.match(r"^\d{2,4}([가-힣]{1,3})", no)
        pfx = mm.group(1) if mm else ""
        if pfx not in WANT_PFX:
            continue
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

json.dump(out, open(os.path.join(RAW, "targets3.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("total", len(out))
