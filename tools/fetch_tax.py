#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 조세심판원 결정례 수집기 — 국가법령정보센터(law.go.kr) 공개 특별행정심판재결례(조세심판원).

  python3 tools/fetch_tax.py scan [pages]            # 목록 훑기 → data/raw/tax_list.json (100건/쪽)
  python3 tools/fetch_tax.py fetch [count] [workers] # 상세 원문 수집 → data/raw/tax_<seq>.json (재개 가능)
  python3 tools/fetch_tax.py status                  # 수집 현황

- 원천: law.go.kr 행정심판재결례 목록(deccSc.do?menuId=7&subMenuId=53&tabMenuId=249)에서
  재결청(decOrg)=조세심판원만 골라 의결일자 내림차순(최신순)으로 받는다.
- 상세: LSW/specialDeccInfoP.do?specialDeccSeq=<seq>&trbClsCd=360101 —
  머리(조세심판원 청구번호·결정일자)와 【세목】【재결요지】【참조결정】【주문】【청구취지】【이유】【관련법령】 원문을 그대로 뽑는다.
- 가짜 결정례는 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 뽑아 쓴다.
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

BASE = "https://www.law.go.kr"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)
LFILE = os.path.join(RAW, "tax_list.json")
ORG = "조세심판원"
TRB = "360101"
LIST_URL = (BASE + "/deccSc.do?menuId=7&subMenuId=53&tabMenuId=249&decOrg=" + urllib.parse.quote(ORG) +
            "&outmax=100&selSort1=2&selSort2=DESC&pg={pg}")
DET_URL = BASE + "/LSW/specialDeccInfoP.do?specialDeccSeq={seq}&trbClsCd=" + TRB
SRC_URL = "https://www.law.go.kr/LSW/specialDeccInfoP.do?specialDeccSeq={seq}&trbClsCd=" + TRB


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


def norm_date(s):
    m = re.match(r"\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*$", s or "")
    if m:
        return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
    m = re.match(r"\s*(\d{4})(\d{2})(\d{2})\s*$", s or "")
    return (m.group(1) + "-" + m.group(2) + "-" + m.group(3)) if m else ""


HEAD_RE = re.compile(r"\[\s*조세심판원\s+(조심\s*[^,\(\]]+?)\s*\(\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*\)\s*\]\s*$")


def parse_list_page(h):
    """deccSc.do 목록 HTML → [{seq, name, org, case_no, date, result, summary}]"""
    out = {}
    for blk in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h):
        m = re.search(r"allDeccView\('(\d+)',\s*'(\d+)'", blk)
        if not m:
            continue
        seq = m.group(1)
        txt = re.sub(r"\s+", " ", html.unescape(strip_tags(blk))).strip()
        if not txt:
            continue
        cur = out.setdefault(seq, {"seq": seq, "name": "", "org": ORG, "case_no": "",
                                   "date": "", "result": "", "summary": ""})
        hm = HEAD_RE.search(txt)
        if hm and not cur["case_no"]:
            nm = txt[:hm.start()].strip()
            nm = re.sub(r"^[\d,]+\s+", "", nm).strip()
            cur["name"] = nm
            cur["case_no"] = re.sub(r"\s+", " ", hm.group(1)).strip()
            cur["date"] = "%s-%02d-%02d" % (hm.group(2), int(hm.group(3)), int(hm.group(4)))
        elif not cur["summary"]:
            s = re.sub(r"^[\d,]+\.?\s*", "", txt).strip()
            if s and s != cur["name"]:
                cur["summary"] = s
    return [v for v in out.values() if v["case_no"]]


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
    ds = sorted(x["date"] for x in d["items"].values() if x.get("date"))
    print(f"누적 목록 {len(d['items'])}건 (전체 {d.get('total')}건) · 날짜 {ds[0] if ds else '-'} ~ {ds[-1] if ds else '-'}")


def parse_detail(seq, h):
    """specialDeccInfoP.do HTML → 조세심판원 결정례 머리와 【세목】【재결요지】… 원문"""
    def hid(name):
        m = re.search(r'id="%s"[^>]*value="([^"]*)"' % name, h) or \
            re.search(r'name="%s"[^>]*value="([^"]*)"' % name, h)
        return html.unescape(m.group(1)).strip() if m else ""

    name = hid("specialDeccNm")
    case_no = hid("specialDeccNo")
    date = norm_date(hid("rlsYd"))
    head = ""
    m = re.search(r'(?is)<div class="ct_sub">\s*<span>\s*\[(.*?)\]\s*</span>', h)
    if m:
        head = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    org = ORG
    if head:
        hm = HEAD_RE.search("[" + head + "]")
        if hm:
            case_no = case_no or re.sub(r"\s+", " ", hm.group(1)).strip()
            date = date or "%s-%02d-%02d" % (hm.group(2), int(hm.group(3)), int(hm.group(4)))
    if not name:
        m = re.search(r'(?is)<div id="conTop".*?<h2>(.*?)</h2>', h)
        if m:
            name = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    case_no = re.sub(r"^조세심판원\s+", "", case_no or "").strip()

    i = h.find('id="conScroll02"')
    j = h.find('id="fSpecialDeccSeq"', i)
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

    d = {
        "seq": seq,
        "name": name,
        "case_no": case_no,
        "date": date,
        "org": org,
        "tax_item": pick("세목"),
        "gist": pick("재결요지"),
        "ref_dec": pick("참조결정", "참고결정"),
        "order": pick("주문"),
        "claim": pick("청구취지"),
        "reason": pick("이유"),
        "law": pick("관련법령", "관련법률"),
        "src": SRC_URL.format(seq=seq),
    }
    return d


def cmd_detail(seq, workers=1):
    path = os.path.join(RAW, f"tax_{seq}.json")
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
    items = sorted(d["items"].values(), key=lambda x: (x.get("date") or "", int(x["seq"])), reverse=True)
    todo = []
    for it in items:
        seq = it["seq"]
        path = os.path.join(RAW, f"tax_{seq}.json")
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
    got = len([f for f in os.listdir(RAW) if f.startswith("tax_") and f != "tax_list.json"])
    print(f"완료 {done}건 · 원문 {got}건 · {time.time() - t0:.0f}s")


def cmd_status():
    got = len([f for f in os.listdir(RAW) if f.startswith("tax_") and f != "tax_list.json"])
    d = load_list()
    print(f"목록 {len(d.get('items') or {})}건 (전체 {d.get('total')}건, {len(d.get('pages_done') or [])}쪽) · 원문 {got}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else 60)
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 500,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 4)
    else:
        cmd_status()
