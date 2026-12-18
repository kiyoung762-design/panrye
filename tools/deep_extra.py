#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 후보 대량 확충 — expand.py deep(DEEP 검색어)의 더 깊은 페이지를 병렬로 긁는다.

  python3 tools/deep_extra.py <cats> <page_from> <page_to> [workers]

- cats: 쉼표 구분 분야(또는 all)
- 결과는 data/raw/search3_<cat>.json 에 기존 항목 위에 합쳐 저장(중복 seq 제거)
- 이미 받은 페이지는 data/raw/deep_pages_done.json 으로 기억해 다시 받지 않는다
- law.go.kr 응답을 그대로 저장할 뿐 가짜 항목은 만들지 않는다
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_prec as fp  # noqa: E402
import expand as ex      # noqa: E402

RAW = fp.RAW
DONE = os.path.join(RAW, "deep_pages_done.json")


def load_done():
    if os.path.exists(DONE):
        try:
            return set(json.load(open(DONE, encoding="utf-8")))
        except Exception:  # noqa: BLE001
            pass
    return set()


def save_done(done):
    json.dump(sorted(done), open(DONE, "w", encoding="utf-8"))


def job(cat, q, pg):
    try:
        rows = fp.search(q, pg=pg)
        return (cat, q, pg, rows, None)
    except Exception as e:  # noqa: BLE001
        return (cat, q, pg, [], str(e))


def main(argv):
    cats = list(ex.DEEP.keys()) if argv[0] == "all" else argv[0].split(",")
    p0, p1 = int(argv[1]), int(argv[2])
    workers = int(argv[3]) if len(argv) > 3 else 4
    done = load_done()
    for cat in cats:
        path = os.path.join(RAW, f"search3_{cat}.json")
        found = {}
        if os.path.exists(path):
            for r in json.load(open(path, encoding="utf-8")):
                found[r["seq"]] = r
        before = len(found)
        jobs = [(cat, q, pg) for q in ex.DEEP[cat] for pg in range(p0, p1 + 1)
                if f"{cat}|{q}|{pg}" not in done]
        if not jobs:
            print(f"[{cat}] 할 일 없음 ({len(found)}건)", flush=True)
            continue
        t0 = time.time()
        n = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for c, q, pg, rows, err in pool.map(lambda j: job(*j), jobs):
                n += 1
                if err:
                    print(f"  ! {cat} {q} p{pg} {err}", flush=True)
                    continue
                for r in rows:
                    if r["seq"] not in found:
                        found[r["seq"]] = dict(r, query=q)
                done.add(f"{cat}|{q}|{pg}")
                if n % 20 == 0:
                    print(f"  {cat} {n}/{len(jobs)} {time.time()-t0:.0f}s → {len(found)}건",
                          flush=True)
                    json.dump(list(found.values()), open(path, "w", encoding="utf-8"),
                              ensure_ascii=False, indent=1)
                    save_done(done)
        json.dump(list(found.values()), open(path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        save_done(done)
        print(f"[{cat}] {before} → {len(found)}건 (+{len(found)-before}) / {time.time()-t0:.0f}s",
              flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
