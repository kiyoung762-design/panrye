#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 7단계 신규 원천 통합 수집기 (재개 가능 · 시간 제한 없음).

  python3 tools/fetch_v7.py [workers] [limit] [seconds]

- 조세심판원 결정례(tax) 최신 6,000건 · 공정거래위원회 결정문(ftc) 전체 · 개인정보 분쟁조정(pipc) 전체 ·
  주택·상가 임대차 분쟁조정(rent/reb) 전체를 차례로 내려받는다.
- 이미 받은 원문(data/raw/*.json)은 건너뛴다. seconds 를 주면 그 시간이 지난 뒤 새 요청을 멈춘다.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch_tax  # noqa: E402
import fetch_ftc  # noqa: E402
import fetch_pipc  # noqa: E402
import fetch_rent  # noqa: E402

RAW = fetch_tax.RAW
TAX_LIMIT = 6000


def pending():
    tasks = []
    # 1) 조세심판원 — 최신순 6,000건
    td = fetch_tax.load_list()
    tax_items = sorted(td["items"].values(), key=lambda x: (x.get("date") or "", int(x["seq"])), reverse=True)
    for it in tax_items[:TAX_LIMIT]:
        p = os.path.join(RAW, "tax_%s.json" % it["seq"])
        if not (os.path.exists(p) and os.path.getsize(p) > 200):
            tasks.append(("tax", it["seq"]))
    # 2) 공정거래위원회 — 전체
    fd = fetch_ftc.load_list()
    for it in fd["items"].values():
        p = os.path.join(RAW, "ftc_%s.json" % it["seq"])
        if not (os.path.exists(p) and os.path.getsize(p) > 200):
            tasks.append(("ftc", it["seq"]))
    # 3) 개인정보 분쟁조정 — 전체
    pd = fetch_pipc.load_list()
    for it in pd["items"].values():
        p = os.path.join(RAW, "pipc_%s.json" % it["seq"])
        if not (os.path.exists(p) and os.path.getsize(p) > 200):
            tasks.append(("pipc", it["seq"]))
    # 4) 임대차 분쟁조정 — 전체 (사례집 PDF 안내 제외)
    rd = fetch_rent.load_list()
    for it in rd["items"].values():
        if it["src"] == "hl" and "사례집" in (it.get("cat") or ""):
            continue
        p = os.path.join(RAW, it["id"] + ".json")
        if not (os.path.exists(p) and os.path.getsize(p) > 200):
            tasks.append(("rent", it))
    return tasks


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
    secs = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    tasks = pending()[:limit]
    t0 = time.time()
    print(f"남은 수집 {len(tasks)}건 · 병렬 {workers} · 제한 {secs or '없음'}s", flush=True)
    deadline = (t0 + secs) if secs else None
    counts = {"tax": 0, "ftc": 0, "pipc": 0, "rent": 0}
    idx = 0

    def work(t):
        kind, arg = t
        if deadline and time.time() > deadline:
            return kind, "skip"
        try:
            if kind == "tax":
                fetch_tax.cmd_detail(arg)
            elif kind == "ftc":
                fetch_ftc.cmd_detail(arg)
            elif kind == "pipc":
                fetch_pipc.cmd_detail(arg)
            else:
                fetch_rent.cmd_detail(arg)
            return kind, "ok"
        except Exception as e:  # noqa: BLE001
            print(f"  ! {kind} {arg}: {e}", flush=True)
            return kind, "err"

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for kind, st in ex.map(work, tasks):
            idx += 1
            if st == "ok":
                counts[kind] += 1
            if idx % 200 == 0:
                print(f"  {idx}/{len(tasks)} {counts} {time.time() - t0:.0f}s", flush=True)
            if deadline and time.time() > deadline and idx % 20 == 0:
                break
    print(f"끝 {idx}건 처리 {counts} · {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
