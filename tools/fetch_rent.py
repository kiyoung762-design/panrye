#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 주택·상가 임대차 분쟁조정 사례 수집기 — 공식 임대차분쟁조정위원회 공개 조정사례.

  python3 tools/fetch_rent.py scan                # 목록 훑기 → data/raw/rent_list.json
  python3 tools/fetch_rent.py fetch [count] [w]   # 상세 원문 수집 → data/raw/rent_<id>.json (재개 가능)
  python3 tools/fetch_rent.py status              # 수집 현황

- 원천 1: 대한법률구조공단 주택·상가건물 임대차분쟁조정위원회 「조정사례」 게시판
  (hldcc.or.kr/hp/li/arrCaseList.do) — 개별 조정사례 전부(id: rent<bbsSn>). 사례집 PDF 안내는 제외.
- 원천 2: 한국부동산원·LH 임대차분쟁조정위원회 「조정사례」 게시판
  (adrhome.reb.or.kr/adrhome/reb/LO010100/goBoard.do?boardNo=11) — 조정사례 45건(id: reb<boardIdx>).
- 상세 본문은 각 기관이 공개한 원문을 그대로 뽑는다. 가짜 사례는 만들지 않는다.
"""
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)
LFILE = os.path.join(RAW, "rent_list.json")

HL_BASE = "https://www.hldcc.or.kr"
HL_LIST = HL_BASE + "/hp/li/arrCaseList.do?pageIndex={pg}"
HL_DET = HL_BASE + "/hp/li/arrCaseDetail.do?bbsSn={sn}"
HL_SRC = HL_BASE + "/hp/li/arrCaseDetail.do?bbsSn={sn}"

REB_BASE = "https://adrhome.reb.or.kr"
REB_KEY = "10307000000002022101716"
REB_LIST = REB_BASE + "/adrhome/reb/LO010100/goBoard.do?boardNo=11&Key=" + REB_KEY + "&pageOffset={off}&pageIndex={pg}&pageSize=10"
REB_DET = REB_BASE + "/adrhome/reb/LO010100/bbs/View.do?Key=" + REB_KEY + "&boardIdx={idx}&boardNo=11"


def get(url, tries=3, sleep=0.7, timeout=45):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": "https://www.hldcc.or.kr/",
    })
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"fetch failed: {url} ({last})")


def strip_tags(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr|h[1-6])>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


def load_list():
    if os.path.exists(LFILE):
        try:
            return json.load(open(LFILE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"pages_done": [], "items": {}}


def save_list(d):
    json.dump(d, open(LFILE, "w", encoding="utf-8"), ensure_ascii=False)


def parse_hl_list(h):
    out = []
    cur_cat = ""
    rows = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h)
    for r in rows:
        m = re.search(r"fn_detail\((\d+)\)", r)
        if not m:
            continue
        tds = [re.sub(r"\s+", " ", html.unescape(strip_tags(x))).strip()
               for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)]
        if len(tds) >= 4:
            cat, title, date = tds[0], tds[1], tds[2]
            cur_cat = cat
        elif len(tds) == 3:
            cat, title, date = cur_cat, tds[0], tds[1]
        else:
            continue
        out.append({"src": "hl", "id": "rent" + m.group(1), "sn": m.group(1),
                    "cat": cat, "name": title, "date": date})
    return out


def parse_reb_list(h):
    out = []
    for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h):
        m = re.search(r"boardIdx=(\d+)", r)
        if not m:
            continue
        idx = m.group(1)
        tds = [re.sub(r"\s+", " ", html.unescape(strip_tags(x))).strip()
               for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)]
        if len(tds) < 6:
            continue
        # NO, 분류, 유형, 제목, 작성일, 조회수
        out.append({"src": "reb", "id": "reb" + idx, "idx": idx, "name": tds[3],
                    "cat": tds[1], "kind": tds[2], "date": tds[4]})
    return out


def cmd_scan():
    d = load_list()
    done = set(d.get("pages_done") or [])
    todo = []
    # 대한법률구조공단: 1~11쪽 (고정)
    for pg in range(1, 12):
        k = f"hl:{pg}"
        if k not in done:
            todo.append(k)
    # 한국부동산원·LH: 1~5쪽
    for pg in range(1, 6):
        k = f"reb:{pg}"
        if k not in done:
            todo.append(k)
    print(f"목록 훑기: 남은 {len(todo)}쪽", flush=True)

    def job(key):
        try:
            kind, pg = key.split(":")
            pg = int(pg)
            if kind == "hl":
                h = get(HL_LIST.format(pg=pg))
                rows = parse_hl_list(h)
            else:
                h = get(REB_LIST.format(off=(pg - 1) * 10, pg=pg))
                rows = parse_reb_list(h)
            return key, rows, None
        except Exception as e:  # noqa: BLE001
            return key, [], str(e)

    with ThreadPoolExecutor(max_workers=3) as ex:
        for key, rows, err in ex.map(job, todo):
            if err:
                print(f"  ! {key}: {err}", flush=True)
                continue
            for r in rows:
                d["items"][r["id"]] = r
            done.add(key)
            d["pages_done"] = sorted(done)
    save_list(d)
    hl = [v for v in d["items"].values() if v["src"] == "hl" and "사례집" not in (v.get("cat") or "")]
    rb = [v for v in d["items"].values() if v["src"] == "reb"]
    print(f"누적 목록 {len(d['items'])}건 (대한법률구조공단 사례 {len(hl)}건 · 한국부동산원·LH {len(rb)}건)")


def parse_hl_detail(sn, h):
    title = ""
    m = re.search(r'(?is)<div class="th">\s*(.*?)\s*</div>', h)
    if m:
        title = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    cat = ""
    m = re.search(r'(?is)<p class="category">(.*?)</p>', h)
    if m:
        cat = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    date = ""
    m = re.search(r"(?is)<li><strong>등록일</strong></li>\s*<li>\s*(\d{4}-\d{2}-\d{2})", h)
    if m:
        date = m.group(1)
    i = h.find('id="hwpEditorBoardContent"')
    body = ""
    e = h.find("<!-- 게시판 상세 :E -->")
    if e < 0:
        e = h.find('class="btn_acbox')
    if i >= 0 and e > i:
        j = h.find("-->", i)
        j = j + 3 if j > 0 else i
        seg = h[j:e]
        body = strip_tags(seg)
        body = re.sub(r"\s*<div class=\"\s*$", "", body).strip()
    elif e > 0:
        k = h.rfind("</ul>", 0, e) + 5
        body = strip_tags(h[k:e]) if k > 5 else ""
    org = ""
    m = re.match(r"^\[([^\]]{2,60})\]", body or "")
    if m:
        org = m.group(1).strip()
    return {"id": "rent" + sn, "src": "hl", "sn": sn, "name": title, "date": date,
            "cat": cat, "org": org or "대한법률구조공단 임대차분쟁조정위원회",
            "text": body, "url": HL_SRC.format(sn=sn)}


def parse_reb_detail(idx, h):
    title = ""
    m = re.search(r'(?is)<p class="tit">(.*?)</p>', h)
    if m:
        title = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    date = ""
    m = re.search(r"(?is)<dt>게시일</dt>\s*<dd>(\d{4}-\d{2}-\d{2})</dd>", h)
    if m:
        date = m.group(1)
    cat = ""
    m = re.search(r"(?is)<th>분류</th>\s*<td[^>]*>\s*<p>(.*?)</p>", h)
    if m:
        cat = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    kind = ""
    m = re.search(r'(?is)<p class="form-dec">(.*?)</p>', h)
    if m:
        kind = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    body = ""
    m = re.search(r'(?is)<div class="editor-wrap">(.*?)</div>', h)
    if m:
        body = strip_tags(m.group(1))
    return {"id": "reb" + idx, "src": "reb", "idx": idx, "name": title, "date": date,
            "cat": cat, "kind": kind, "org": "한국부동산원·LH 임대차분쟁조정위원회",
            "text": body, "url": REB_DET.format(idx=idx)}


def cmd_detail(it):
    path = os.path.join(RAW, it["id"] + ".json")
    if os.path.exists(path) and os.path.getsize(path) > 200:
        return
    try:
        if it["src"] == "hl":
            h = get(HL_DET.format(sn=it["sn"]))
            d = parse_hl_detail(it["sn"], h)
        else:
            h = get(REB_DET.format(idx=it["idx"]))
            d = parse_reb_detail(it["idx"], h)
        if len(d.get("text") or "") < 60:
            return
        if not d.get("name"):
            d["name"] = it.get("name") or ""
        if not d.get("date"):
            d["date"] = it.get("date") or ""
        if not d.get("cat"):
            d["cat"] = it.get("cat") or ""
        _tmp = path + ".tmp"
        json.dump(d, open(_tmp, "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(_tmp, path)
        try: os.remove(path + ".fail")
        except OSError: pass
    except Exception as e:  # noqa: BLE001
        try: open(path + ".fail", "w").write("fail")
        except OSError: pass
        print(f"  ! {it['id']}: {e}", flush=True)


def cmd_fetch(count, workers):
    d = load_list()
    todo = []
    for it in d["items"].values():
        if it["src"] == "hl" and "사례집" in (it.get("cat") or ""):
            continue
        path = os.path.join(RAW, it["id"] + ".json")
        if os.path.exists(path) and os.path.getsize(path) > 200:
            continue
        if os.path.exists(path + ".fail"):
            continue
        todo.append(it)
        if len(todo) >= count:
            break
    print(f"상세 수집: 남은 대상 {len(todo)}건 · 병렬 {workers}", flush=True)
    t0 = time.time()

    def job(it):
        return it["id"], cmd_detail(it)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for _ in ex.map(job, todo):
            pass
    got = len([f for f in os.listdir(RAW) if (f.startswith("rent") or f.startswith("reb")) and f.endswith(".json") and f != "rent_list.json"])
    print(f"완료 {len(todo)}건 · 원문 {got}건 · {time.time() - t0:.0f}s")


def cmd_status():
    got = len([f for f in os.listdir(RAW) if (f.startswith("rent") or f.startswith("reb")) and f.endswith(".json") and f != "rent_list.json"])
    d = load_list()
    print(f"목록 {len(d.get('items') or {})}건 · 원문 {got}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan()
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 500,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 3)
    else:
        cmd_status()
