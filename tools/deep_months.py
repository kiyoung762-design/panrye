#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 후보 대량 확충 3 — 대법원 판례를 선고일자 '월' 단위로 나눠 전수에 가깝게 훑는다.

  python3 tools/deep_months.py <from_year> <to_year> [workers]

- 국가법령정보센터 판례 검색은 한 검색어당 900~1,000건 안팎에서 페이징이 끝난다.
  넓은 검색어(상고·원고…)는 이 상한에 먼저 걸려 오래된 판례가 뒤로 밀려나므로,
  선고일자 범위(prncYdStart/prncYdEnd)로 한 달씩 잘라 빈 검색어(전체)로 내려간다.
- 대법원(curtKnd=400201)만. 결과는 deep_generic.py 와 같은 data/raw/search4_<분야>.json 에 합쳐 저장한다.
- 받은 달·쪽은 data/raw/month_pages_done.json 에 기억해 다시 받지 않는다.
- law.go.kr 응답을 그대로 저장할 뿐 가짜 항목은 만들지 않는다.
"""
import calendar
import json
import os
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_prec as fp  # noqa: E402
import daily_expand as de  # noqa: E402
import deep_generic as dg  # noqa: E402

RAW = fp.RAW
DONE = os.path.join(RAW, "month_pages_done.json")


def load_done():
    if os.path.exists(DONE):
        try:
            return set(json.load(open(DONE, encoding="utf-8")))
        except Exception:  # noqa: BLE001
            pass
    return set()


def save_done(done):
    json.dump(sorted(done), open(DONE, "w", encoding="utf-8"))


def month_search(start, end, pg=1, outmax=90):
    url = ("/precSc.do?menuId=6&subMenuId=44&tabMenuId=213&tabMenuIdx=1&outmax=%d&pg=%d"
           "&query=&query2=&evtKnd=&caseGd=&curtKnd=400201&lsBasicDts="
           "&prncYdStart=%s&prncYdEnd=%s&curtNm=&orgCls=&selSort1=&selSort2=")
    html = fp.get(url % (outmax, pg, start, end))
    tot = re.search(r"총\s*<span>([\d,]+)</span>건", html)
    total = int(tot.group(1).replace(",", "")) if tot else 0
    out = {}
    for blk in fp.ROW_RE.findall(html):
        m = fp.SEQ_RE.search(blk)
        if not m:
            continue
        txt = re.sub(r"\s+", " ", fp.strip_tags(blk)).strip()
        if not txt:
            continue
        is_excerpt = '<p class="tx"' in blk
        if not is_excerpt:
            txt = re.sub(r"^[\d,]+\s+", "", txt)
        cur = out.setdefault(m.group(1), {"seq": m.group(1), "title": "", "snippet": ""})
        if is_excerpt:
            cur["snippet"] = cur["snippet"] or txt
        else:
            cur["title"] = cur["title"] or txt
    return total, [v for v in out.values() if v["title"]]


def job(args):
    start, end, pg = args
    try:
        total, rows = month_search(start, end, pg)
        return (start, pg, total, rows, None)
    except Exception as e:  # noqa: BLE001
        return (start, pg, 0, [], str(e))


def months(y0, y1):
    for y in range(y0, y1 + 1):
        for m in range(1, 13):
            last = calendar.monthrange(y, m)[1]
            yield f"{y}-{m:02d}-01", f"{y}-{m:02d}-{last:02d}"


def main(argv):
    y0, y1 = int(argv[0]), int(argv[1])
    workers = int(argv[2]) if len(argv) > 2 else 8
    done = load_done()
    found = {}
    for cat in de.CATS:
        path = os.path.join(RAW, f"search4_{cat}.json")
        d = {}
        if os.path.exists(path):
            for r in json.load(open(path, encoding="utf-8")):
                d[r["seq"]] = r
        found[cat] = d

    # 1단계: 각 달 1쪽을 읽어 총건수를 보고, 필요한 만큼 쪽을 잇는다
    todo = [(s, e) for s, e in months(y0, y1)]
    jobs = []
    first = [j for j in todo if f"m|{j[0]}|1" not in done]
    t0 = time.time()
    n_new = 0
    added = 0
    total_pages = 0
    for start, pg, total, rows, err in ThreadPoolExecutor(max_workers=workers).map(
            lambda j: job((j[0], j[1], 1)), first):
        start, end = start, start[:8] + f"{calendar.monthrange(int(start[:4]), int(start[5:7]))[1]:02d}"
        done.add(f"m|{start}|1")
        if err:
            print(f"  ! {start} p1 {err}", flush=True)
            continue
        total_pages += 1
        for r in rows:
            if not dg.valid_row(r):
                continue
            cat = dg.cat_of(r)
            if r["seq"] not in found[cat]:
                found[cat][r["seq"]] = dict(r, query="month:" + start[:7])
                added += 1
        # 1쪽에서 본 결과 수로 전체 쪽수를 어림한다(최대 12쪽 상한)
        pages = min(12, max(1, (total + 89) // 90))
        for p in range(2, pages + 1):
            if f"m|{start}|{p}" not in done:
                jobs.append((start, end, p))

    def run_batch(batch):
        nonlocal added, total_pages
        for start, pg, total, rows, err in ThreadPoolExecutor(max_workers=workers).map(lambda a: job(a), batch):
            start_key = start
            done.add(f"m|{start_key}|{pg}")
            total_pages += 1
            if err:
                print(f"  ! {start_key} p{pg} {err}", flush=True)
                continue
            for r in rows:
                if not dg.valid_row(r):
                    continue
                cat = dg.cat_of(r)
                if r["seq"] not in found[cat]:
                    found[cat][r["seq"]] = dict(r, query="month:" + start_key[:7])
                    added += 1
            if total_pages % 100 == 0:
                print(f"  {total_pages}쪽 {time.time()-t0:.0f}s → 새 후보 +{added}", flush=True)
                for cat in de.CATS:
                    json.dump(list(found[cat].values()),
                              open(os.path.join(RAW, f"search4_{cat}.json"), "w", encoding="utf-8"),
                              ensure_ascii=False, indent=1)
                save_done(done)

    # 2단계: 남은 쪽들을 100개씩 나눠 돌린다
    for i in range(0, len(jobs), 100):
        run_batch(jobs[i:i + 100])

    for cat in de.CATS:
        json.dump(list(found[cat].values()),
                  open(os.path.join(RAW, f"search4_{cat}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    save_done(done)
    counts = " ".join(f"{c}={len(v)}" for c, v in found.items() if v)
    print(f"완료 {total_pages}쪽 / {time.time()-t0:.0f}s → 새 후보 +{added} / {counts}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
