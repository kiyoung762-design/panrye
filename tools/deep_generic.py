#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 후보 대량 확충 2 — 대법원 전용(curtKnd=400201) 넓은 검색어의 깊은 페이지를 병렬로 긁는다.

  python3 tools/deep_generic.py <queries_csv|all> <page_from> <page_to> [workers]

- 넓은 검색어(예: 소유권·등기·취소·증거)로 대법원 판례만 골라 깊은 페이지까지 내려간다.
  기존 DEEP 검색어는 50페이지 안팎에서 끝나 더 받을 후보가 없어서, 이 수집기가 필요했다.
- 결과는 사건번호 접두어·사건명으로 분야를 가늠해 data/raw/search4_<cat>.json 에 합쳐 저장한다.
- 이미 받은 페이지는 data/raw/gen_pages_done.json 으로 기억해 다시 받지 않는다.
- law.go.kr 응답을 그대로 저장할 뿐 가짜 항목은 만들지 않는다.
"""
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
import build as bd  # noqa: E402

RAW = fp.RAW
DONE = os.path.join(RAW, "gen_pages_done.json")
CURT = "&curtKnd=400201"      # 대법원만

GEN = {
    "상고이유": 789, "원심": 821, "위법": 592, "증거": 379, "청구": 295, "취소": 327,
    "무효": 139, "손해배상": 106, "판단": 684, "법리": 570, "계약": 198, "소유권": 162,
    "책임": 152, "과실": 67, "원고": 602, "피고": 576, "소송": 501, "기각": 621,
    "파기": 311, "등기": 164, "채무": 121, "손해": 151, "배상": 109, "청구권": 71,
    "민법": 77, "행정": 111, "주식": 278,
    # 2차 넓은 검색어(2026-12-18 5만 건 확장): 판결·처분·등기·세금·집행 등 사건명에 흔한 낱말
    "판결": 400, "항소": 400, "상고": 500, "법원": 400, "처분": 300, "허가": 200,
    "등록": 200, "면허": 200, "세금": 200, "압류": 200, "경매": 200, "저당": 200,
    "임대": 200, "보증금": 200, "해지": 200, "위자료": 200, "상속": 200, "친권": 200,
    "징계": 200, "해고": 200, "산재": 200, "교통": 200, "과태료": 200, "집행": 200,
    "가처분": 200, "부당이득": 200, "손해배상청구": 200, "공사대금": 200, "퇴직금": 200,
    "양육비": 200, "재산분할": 200, "등기부": 200, "영업허가": 200, "건축허가": 200,
    "토지수용": 200, "손실보상": 200, "국가배상": 200, "불법행위": 200, "채무불이행": 200,
    "이행강제금": 200, "명도": 200, "배당이의": 200, "가압류": 200, "보험금": 200,
}


def load_done():
    if os.path.exists(DONE):
        try:
            return set(json.load(open(DONE, encoding="utf-8")))
        except Exception:  # noqa: BLE001
            pass
    return set()


def save_done(done):
    json.dump(sorted(done), open(DONE, "w", encoding="utf-8"))


def search_court(query, pg=1, outmax=90):
    """fetch_prec.search 와 같은 파싱 + 대법원 필터(curtKnd=400201)."""
    url = (f"/precSc.do?menuId=6&subMenuId=44&tabMenuId=213"
           f"&query={urllib.parse.quote(query)}&pg={pg}&outmax={outmax}{CURT}")
    html = fp.get(url)
    rows = []
    for blk in fp.ROW_RE.findall(html):
        m = fp.SEQ_RE.search(blk)
        if not m:
            continue
        txt = fp.strip_tags(blk)
        txt = re.sub(r"\s+", " ", txt).strip()
        if not txt:
            continue
        is_excerpt = '<p class="tx"' in blk
        if not is_excerpt:
            txt = re.sub(r"^\d{1,3}\s+", "", txt)
        rows.append({"seq": m.group(1), "text": txt, "excerpt": is_excerpt})
    out = {}
    for r in rows:
        cur = out.setdefault(r["seq"], {"seq": r["seq"], "title": "", "snippet": ""})
        if r["excerpt"]:
            cur["snippet"] = cur["snippet"] or r["text"]
        else:
            cur["title"] = cur["title"] or r["text"]
    return [v for v in out.values() if v["title"]]


def valid_row(r):
    """daily_expand.build_pool 과 같은 기준: 대법원·헌재 + 생활 사건번호 + 절차성 사건 제외."""
    t = r.get("title") or ""
    m = de.CASE_RE.search(t)
    if not m:
        return False
    if "대법원" not in t and "헌법재판소" not in t:
        return False
    pfx = re.match(r"^\d{2,4}([가-힣]{1,3})", m.group(2))
    if not pfx or pfx.group(1) not in de.GOOD_PFX:
        return False
    if de.SKIP_NAME.search(t.split("[")[0]):
        return False
    return True


def cat_of(r):
    """사건번호 접두어·사건명으로 분야를 가늠(build.py 와 같은 규칙의 사건명 단계)."""
    t = r.get("title") or ""
    m = de.CASE_RE.search(t)
    if not m:
        return "civil"
    name = re.sub(r"\s*\[.*$", "", t).strip()
    try:
        cat, _by_name = bd.classify_why(m.group(2), name)
        return cat
    except Exception:  # noqa: BLE001
        return "civil"


def job(q, pg):
    try:
        rows = search_court(q, pg)
        return (q, pg, rows, None)
    except Exception as e:  # noqa: BLE001
        return (q, pg, [], str(e))


def main(argv):
    qarg, p0, p1 = argv[0], int(argv[1]), int(argv[2])
    workers = int(argv[3]) if len(argv) > 3 else 6
    queries = list(GEN.keys()) if qarg == "all" else qarg.split(",")
    done = load_done()

    # 분야별 저장 그릇을 메모리에 올린다
    found = {}
    for cat in de.CATS:
        path = os.path.join(RAW, f"search4_{cat}.json")
        d = {}
        if os.path.exists(path):
            for r in json.load(open(path, encoding="utf-8")):
                d[r["seq"]] = r
        found[cat] = d

    jobs = [(q, pg) for q in queries for pg in range(p0, p1 + 1)
            if f"g|{q}|{pg}" not in done]
    if not jobs:
        print("할 일 없음", flush=True)
        return 0
    print(f"검색 {len(jobs)}쪽 (검색어 {len(queries)}개 × {p0}~{p1}쪽)", flush=True)
    t0 = time.time()
    n = 0
    added = 0
    for q, pg, rows, err in ThreadPoolExecutor(max_workers=workers).map(lambda j: job(*j), jobs):
        n += 1
        if err:
            print(f"  ! {q} p{pg} {err}", flush=True)
            continue
        done.add(f"g|{q}|{pg}")
        for r in rows:
            if not valid_row(r):
                continue
            cat = cat_of(r)
            if r["seq"] not in found[cat]:
                found[cat][r["seq"]] = dict(r, query=q)
                added += 1
        if n % 20 == 0:
            print(f"  {n}/{len(jobs)} {time.time()-t0:.0f}s → 새 후보 +{added}", flush=True)
            for cat in de.CATS:
                json.dump(list(found[cat].values()),
                          open(os.path.join(RAW, f"search4_{cat}.json"), "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
            save_done(done)
    for cat in de.CATS:
        json.dump(list(found[cat].values()),
                  open(os.path.join(RAW, f"search4_{cat}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    save_done(done)
    counts = " ".join(f"{c}={len(v)}" for c, v in found.items() if v)
    print(f"완료 {n}쪽 / {time.time()-t0:.0f}s → 새 후보 +{added} / {counts}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
