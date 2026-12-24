#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 공정거래위원회 결정문 수집기 — 국가법령정보센터(law.go.kr) 공개 위원회 결정문(공정거래위원회).

  python3 tools/fetch_ftc.py scan [pages]            # 목록 훑기 → data/raw/ftc_list.json (100건/쪽)
  python3 tools/fetch_ftc.py fetch [count] [workers] # 상세 원문 수집 → data/raw/ftc_<seq>.json (재개 가능)
  python3 tools/fetch_ftc.py status                  # 수집 현황

- 원천: law.go.kr 위원회결정문 목록(decsnDocSc.do?menuId=7&subMenuId=713&tabMenuId=715&cmt=460101)
  공정거래위원회 결정문 전체 8,351건.
- 상세: LSW/ftcInfoP.do?ftcSeq=<seq>&cmtClsCd=460101 —
  머리(회의·의결번호)와 【결정요지】【주문】【신청취지】【이유】【위원정보】【별지】 등 원문을 그대로 뽑는다.
- 가짜 결정문은 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 뽑아 쓴다.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://www.law.go.kr"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)
LFILE = os.path.join(RAW, "ftc_list.json")
CMT = "460101"
LIST_URL = (BASE + "/LSW/decsnDocSc.do?menuId=7&subMenuId=713&tabMenuId=715&cmt=" + CMT +
            "&outmax=100&selSort1=2&selSort2=DESC&pg={pg}")
DET_URL = BASE + "/LSW/ftcInfoP.do?ftcSeq={seq}&cmtClsCd=" + CMT
SRC_URL = "https://www.law.go.kr/LSW/ftcInfoP.do?ftcSeq={seq}&cmtClsCd=" + CMT


def get(url, tries=3, sleep=0.7, timeout=45):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": "https://www.law.go.kr/",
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


HEAD_RE = re.compile(r"\[\s*(.*?)\s*\]\s*$")


def parse_list_page(h):
    """decsnDocSc.do 목록 HTML → [{seq, name, org, case_no, date, result, summary}]"""
    out = {}
    for blk in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h):
        m = re.search(r"decsnDocView\('(\d+)',\s*'(\d+)'", blk)
        if not m:
            continue
        seq = m.group(1)
        txt = re.sub(r"\s+", " ", html.unescape(strip_tags(blk))).strip()
        if not txt:
            continue
        cur = out.setdefault(seq, {"seq": seq, "name": "", "org": "공정거래위원회", "case_no": "",
                                   "date": "", "result": "", "summary": ""})
        hm = HEAD_RE.search(txt)
        # 제목 줄: '…에 대한 건 [ 의 결 제 2026 - 239 호, 공정거래위원회 ]'
        if hm and ("의 결" in hm.group(1) or "의결" in hm.group(1) or "공정거래위원회" in hm.group(1)) and not cur["name"]:
            nm = txt[:hm.start()].strip()
            nm = re.sub(r"^[\d,]+\s+", "", nm).strip()
            cur["name"] = nm
            cur["result"] = re.sub(r"\s+", " ", hm.group(1)).strip()
        elif not cur["summary"]:
            s = re.sub(r"^[\d,]+\.?\s*", "", txt).strip()
            if s and s != cur["name"]:
                cur["summary"] = s
    return [v for v in out.values() if v["name"]]


def load_list():
    if os.path.exists(LFILE):
        try:
            return json.load(open(LFILE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"pages_done": [], "total": 0, "items": {}}


def save_list(d):
    json.dump(d, open(LFILE, "w", encoding="utf-8"), ensure_ascii=False)


def cmd_scan(pages):
    d = load_list()
    done = set(d.get("pages_done") or [])
    todo = [p for p in range(1, pages + 1) if p not in done]
    print(f"목록 훑기: page 1~{pages} (남은 {len(todo)}쪽)", flush=True)

    def job(pg):
        try:
            h = get(LIST_URL.format(pg=pg))
            tot = re.search(r'class="total">총\s*<span>([\d,]+)</span>건', h)
            rows = parse_list_page(h)
            return pg, (int(tot.group(1).replace(",", "")) if tot else 0), rows, None
        except Exception as e:  # noqa: BLE001
            return pg, 0, [], str(e)

    with ThreadPoolExecutor(max_workers=3) as ex:
        for pg, tot, rows, err in ex.map(job, todo):
            if err:
                print(f"  ! page {pg}: {err}", flush=True)
                continue
            if tot:
                d["total"] = tot
            for r in rows:
                d["items"][r["seq"]] = r
            done.add(pg)
            d["pages_done"] = sorted(done)
            if len(done) % 10 == 0:
                print(f"  page {pg} 누적 {len(d['items'])}건", flush=True)
    save_list(d)
    print(f"누적 목록 {len(d['items'])}건 (전체 {d.get('total')}건)")


DATE_RX = re.compile(r"(?:심의\s*종결일|심의종결일|의결\s*일자|의결일자|결정\s*일자|결정일자|의결일|결정일)\s*[:：]?\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?")


def parse_detail(seq, h):
    def hid(name):
        m = re.search(r'id="%s"[^>]*value="([^"]*)"' % name, h) or \
            re.search(r'name="%s"[^>]*value="([^"]*)"' % name, h)
        return html.unescape(m.group(1)).strip() if m else ""

    name = hid("pTitle")
    case_no = hid("pAncNo")
    head = ""
    m = re.search(r'(?is)<div class="ct_sub">\s*<span>\s*\[(.*?)\]\s*</span>', h)
    if m:
        head = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    if not name:
        m = re.search(r'(?is)<div id="conTop".*?<h2>(.*?)</h2>', h)
        if m:
            name = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()

    i = h.find('id="conScroll02"')
    j = h.find('id="fFtcSeq"', i)
    body = h[i:j] if i >= 0 and j > i else h

    secs = {}
    parts = re.split(r"(?is)<h4[^>]*>(.*?)</h4>", body)
    for k in range(1, len(parts) - 1, 2):
        label = re.sub(r"[\s【】\[\]〈〉<>]", "", html.unescape(strip_tags(parts[k])))
        txt = strip_tags(parts[k + 1])
        txt = re.sub(r"\n{2,}", "\n", txt).strip()
        if label and label not in secs:
            secs[label] = txt

    def pick(*labels):
        for lb in labels:
            if secs.get(lb):
                return secs[lb]
        return ""

    gist = pick("결정요지")
    order = pick("주문")
    claim = pick("신청취지")
    reason = pick("이유")
    if not reason:
        reason = pick("시정권고이유")
    if not order:
        order = pick("시정권고사항")
    date = ""
    if gist:
        dm = DATE_RX.search(gist)
        if dm:
            date = "%s-%02d-%02d" % (dm.group(1), int(dm.group(2)), int(dm.group(3)))
    if not date:
        dm = DATE_RX.search(body[:4000])
        if dm:
            date = "%s-%02d-%02d" % (dm.group(1), int(dm.group(2)), int(dm.group(3)))
    case_no = case_no or ""
    if not case_no and gist:
        cm = re.search(r"사건번호\s*[:：]\s*([^\n]+?)(?:\n|$)", gist)
        if cm:
            case_no = cm.group(1).strip()
    return {
        "seq": seq,
        "name": name,
        "case_no": case_no,
        "date": date,
        "org": "공정거래위원회",
        "head": head,
        "gist": gist,
        "order": order,
        "claim": claim,
        "reason": reason,
        "extra": " ".join(v for k, v in secs.items()
                          if k not in ("결정요지", "주문", "신청취지", "이유", "시정권고이유", "시정권고사항"))[:2500],
        "src": SRC_URL.format(seq=seq),
    }


def cmd_detail(seq):
    path = os.path.join(RAW, f"ftc_{seq}.json")
    if os.path.exists(path) and os.path.getsize(path) > 200:
        return
    try:
        h = get(DET_URL.format(seq=seq))
        d = parse_detail(seq, h)
        if len(d["gist"]) + len(d["order"]) + len(d["reason"]) + len(d["claim"]) < 60:
            return
        _tmp = path + ".tmp"
        json.dump(d, open(_tmp, "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(_tmp, path)
        try: os.remove(path + ".fail")
        except OSError: pass
    except Exception as e:  # noqa: BLE001
        try: open(path + ".fail", "w").write("fail")
        except OSError: pass
        print(f"  ! {seq}: {e}", flush=True)


def cmd_fetch(count, workers):
    d = load_list()
    # 목록 순서(의결일자 내림차순)를 그대로 쓴다 — 날짜는 상세에서 채운다
    items = list(d["items"].values())
    todo = []
    for it in items:
        seq = it["seq"]
        path = os.path.join(RAW, f"ftc_{seq}.json")
        if os.path.exists(path) and os.path.getsize(path) > 200:
            continue
        if os.path.exists(path + ".fail"):
            continue
        todo.append(seq)
        if len(todo) >= count:
            break
    print(f"상세 수집: 남은 대상 {len(todo)}건 · 병렬 {workers}", flush=True)
    t0 = time.time()
    done = 0

    def job(seq):
        return seq, cmd_detail(seq)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for seq, _ in ex.map(job, todo):
            done += 1
            if done % 100 == 0:
                print(f"  {done}/{len(todo)}건 {time.time() - t0:.0f}s", flush=True)
    got = len([f for f in os.listdir(RAW) if f.startswith("ftc_") and f != "ftc_list.json"])
    print(f"완료 {done}건 · 원문 {got}건 · {time.time() - t0:.0f}s")


def cmd_status():
    got = len([f for f in os.listdir(RAW) if f.startswith("ftc_") and f != "ftc_list.json"])
    d = load_list()
    print(f"목록 {len(d.get('items') or {})}건 (전체 {d.get('total')}건, {len(d.get('pages_done') or [])}쪽) · 원문 {got}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else 84)
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 500,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 6)
    else:
        cmd_status()
