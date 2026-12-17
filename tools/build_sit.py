#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""상황별 변론 템플릿(tools/sit/*.json)을 합쳐 data/sit.json 으로 만든다.

- 상황 유형(SIT)과 쟁점 변형(MOD)을 분리해 두고, 앱이 질문에 맞춰 조합한다.
- 서버 없이 클라이언트에서 매칭하므로 서버비는 0원.
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "sit")
OUT = os.path.join(ROOT, "data", "sit.json")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    types, mods = [], []
    for path in sorted(glob.glob(os.path.join(SRC, "*.json"))):
        data = load(path)
        base = os.path.basename(path)
        if "modifier" in base:
            mods += data
        else:
            types += data
    seen = set()
    out_t = []
    for t in types:
        key = t["id"]
        if key in seen:
            print("dup type", key)
            continue
        seen.add(key)
        for f in ("cat", "t", "k", "p", "r", "e", "f", "q"):
            if f not in t:
                print("missing", key, f)
        out_t.append(t)
    seenm = set()
    out_m = []
    for m in mods:
        if m["id"] in seenm:
            print("dup mod", m["id"])
            continue
        seenm.add(m["id"])
        re.compile(m["re"])            # 정규식 문법 검사
        out_m.append(m)
    cats = {}
    for t in out_t:
        cats[t["cat"]] = cats.get(t["cat"], 0) + 1
    payload = {
        "version": "20261218-1",
        "types": out_t,
        "mods": out_m,
        "cats": cats,
        "combos": len(out_t) * len(out_m),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print("types", len(out_t), "mods", len(out_m), "combos", payload["combos"])
    print("cats", cats)
    print("size", os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    sys.exit(main())
