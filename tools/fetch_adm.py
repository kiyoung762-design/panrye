#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 행정심판재결례(중앙행정심판위원회 = 국민권익위원회) 수집기 — 국가법령정보센터(law.go.kr) 공개 재결례.

  python3 tools/fetch_adm.py scan [pages]        # 목록 훑기 → data/raw/adm_list.json
  python3 tools/fetch_adm.py fetch [count] [workers]  # 상세 원문 수집 → data/raw/adm_<seq>.json (재개 가능)
  python3 tools/fetch_adm.py status              # 수집 현황

- 원천: law.go.kr 행정심판재결례 목록(deccSc.do?menuId=7&subMenuId=53&tabMenuId=249)에서
  재결청(decOrg)=국민권익위원회(중앙행정심판위원회)만 골라 의결일자 내림차순(최신순)으로 받는다.
  전체 29,742건 중 최신 1.5만 건 안팎을 채운다.
- 상세: LSW/deccInfoP.do?deccSeq=<seq> — 머리(국민권익위원회 사건번호, 재결일자, 재결결과)와
  【재결요지】【주문】【청구취지】【이유】 원문을 그대로 뽑는다.
- 가짜 재결례는 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 뽑아 쓴다.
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
LFILE = os.path.join(RAW, "adm_list.json")
ORG = "국민권익위원회"
LIST_URL = (BASE + "/deccSc.do?menuId=7&subMenuId=53&tabMenuId=249&decOrg=" + urllib.parse.quote(ORG) +
            "&outmax=100&selSort1=2&selSort2=DESC&pg={pg}")
DET_URL = BASE + "/LSW/deccInfoP.do?deccSeq={seq}"
SRC_URL = "https://www.law.go.kr/LSW/deccInfoP.do?deccSeq={seq}"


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


HEAD_RE = re.compile(r"\[\s*([^\[\]]+?)\s+([^,\]]+),\s*(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.?)\s*(?:,\s*([^\]]*?))?\s*\]\s*$")


def parse_list_page(h):
    """deccSc.do 목록 HTML → [{seq, name, org, case_no, date, result, summary}]"""
    out = {}
    for blk in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h):
        m = re.search(r"allDeccView\('(\d+)'", blk)
        if not m:
            continue
        seq = m.group(1)
        txt = re.sub(r"\s+", " ", html.unescape(strip_tags(blk))).strip()
        if not txt:
            continue
        cur = out.setdefault(seq, {"seq": seq, "name": "", "org": "", "case_no": "",
                                   "date": "", "result": "", "summary": ""})
        hm = HEAD_RE.search(txt)
        if hm and not cur["case_no"]:
            nm = txt[:hm.start()].strip()
            nm = re.sub(r"^[\d,]+\s+", "", nm).strip()
            cur["name"] = nm
            cur["org"] = hm.group(1).strip()
            cur["case_no"] = hm.group(2).strip()
            cur["date"] = norm_date(hm.group(3))
            cur["result"] = (hm.group(4) or "").strip()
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

    with ThreadPoolExecutor(max_workers=4) as ex:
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
            if len(done) % 20 == 0:
                print(f"  page {pg} 누적 {len(d['items'])}건", flush=True)
    save_list(d)
    ds = sorted(x["date"] for x in d["items"].values() if x.get("date"))
    print(f"누적 목록 {len(d['items'])}건 (전체 {d.get('total')}건) · 날짜 {ds[0] if ds else '-'} ~ {ds[-1] if ds else '-'}")


def parse_detail(seq, h):
    """deccInfoP.do HTML → 재결요지·주문·청구취지·이유·머리 정보"""
    def hid(name):
        m = re.search(r'id="%s"[^>]*value="([^"]*)"' % name, h) or \
            re.search(r'name="%s"[^>]*value="([^"]*)"' % name, h)
        return html.unescape(m.group(1)).strip() if m else ""

    name = hid("deccNm")
    case_no = hid("deccNo")
    rls = hid("rlsYd")
    date = norm_date(rls)
    m = re.search(r'(?is)<div class="ct_sub">\s*<span>\s*\[(.*?)\]\s*</span>', h)
    head = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip() if m else ""
    org, result = "", ""
    if head:
        hm = HEAD_RE.search("[" + head + "]")
        if hm:
            org = hm.group(1).strip()
            case_no = case_no or hm.group(2).strip()
            date = date or norm_date(hm.group(3))
            result = (hm.group(4) or "").strip()
    if not name:
        m = re.search(r'(?is)<div id="conTop".*?<h2>(.*?)</h2>', h)
        if m:
            name = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()

    i = h.find('id="conScroll02"')
    j = h.find('id="fDeccSeq"', i)
    body = h[i:j] if i >= 0 else h
    if i >= 0 and j > 0:
        cut = body.rfind('<input')
        if cut > 0:
            body = body[:cut]
    # <h4> 섹션 분리 — 【재결요지】 【주문】 【청구취지】 【이유】 (그 밖의 제목도 그대로)
    secs = {}
    parts = re.split(r"(?is)<h4[^>]*>(.*?)</h4>", body)
    for k in range(1, len(parts) - 1, 2):
        label = re.sub(r"[\s【】\[\]〈〉<>]", "", html.unescape(strip_tags(parts[k])))
        txt = strip_tags(parts[k + 1])
        txt = re.sub(r"\n{2,}", "\n", txt).strip()
        if label:
            secs[label] = txt
    # 혹시 h4 대신 라벨이 본문에 들어 있는 경우(구형) 대비 — 이유/주문 문서 전체에서 한 번 더 찾는다
    summary = secs.get("재결요지") or secs.get("재결요지및주문") or ""
    order = secs.get("주문") or ""
    claim = secs.get("청구취지") or secs.get("청구의취지") or ""
    reason = secs.get("이유") or ""
    if not reason and not order:
        whole = strip_tags(body)
        mo = re.search(r"[【\[]\s*주\s*문\s*[】\]]\s*(.*?)(?=[【\[]\s*이\s*유\s*[】\]]|$)", whole, re.S)
        mr = re.search(r"[【\[]\s*이\s*유\s*[】\]]\s*(.*)$", whole, re.S)
        order = order or (mo.group(1).strip() if mo else "")
        reason = reason or (mr.group(1).strip() if mr else "")
    return {"name": name, "case_no": case_no, "date": date, "org": org, "result": result,
            "summary": summary, "order": order, "claim": claim, "reason": reason}


def cmd_fetch(count, workers=6):
    d = load_list()
    items = list(d["items"].values())
    for x in items:
        if x.get("date"):
            p = str(x["date"]).split("-")
            if len(p) == 3:
                x["date"] = "%s-%02d-%02d" % (p[0], int(p[1]), int(p[2]))
    items.sort(key=lambda x: (x.get("date", ""), x.get("case_no", ""), x.get("seq", "")), reverse=True)

    def have(seq):
        p = os.path.join(RAW, f"adm_{seq}.json")
        return os.path.exists(p) and os.path.getsize(p) > 300

    todo = [x for x in items if not have(x["seq"])]
    print(f"상세 수집 대상 {len(todo)}건 중 이번에 {count}건 (이미 있음 {len(items) - len(todo)}건)", flush=True)
    todo = todo[:count]

    def job(it):
        seq = it["seq"]
        try:
            h = get(DET_URL.format(seq=seq))
            det = parse_detail(seq, h)
            total_len = len(det["summary"]) + len(det["order"]) + len(det["claim"]) + len(det["reason"])
            if not det["name"] or total_len < 120:
                return seq, "empty"
            rec = {
                "id": "adm" + seq,
                "seq": seq,
                "decc_seq": seq,
                "src": SRC_URL.format(seq=seq),
                "name": det["name"] or it.get("name") or "",
                "case_no": det["case_no"] or it.get("case_no") or "",
                "org": det["org"] or it.get("org") or ORG,
                "court": det["org"] or it.get("org") or ORG,
                "date": det["date"] or it.get("date") or "",
                "result": det["result"] or it.get("result") or "",
                "list_summary": it.get("summary") or "",
                "summary": det["summary"],
                "order": det["order"],
                "claim": det["claim"],
                "reason": det["reason"],
            }
            json.dump(rec, open(os.path.join(RAW, f"adm_{seq}.json"), "w", encoding="utf-8"),
                      ensure_ascii=False)
            return seq, "ok"
        except Exception as e:  # noqa: BLE001
            return seq, f"fail:{e}"

    t0 = time.time()
    ok = empty = fail = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (seq, st) in enumerate(ex.map(job, todo), 1):
            if st == "ok":
                ok += 1
            elif st == "empty":
                empty += 1
            else:
                fail += 1
                print(f"  ! {seq} {st}", flush=True)
            if i % 200 == 0:
                print(f"  진행 {i}/{len(todo)} ok={ok} empty={empty} fail={fail} ({time.time()-t0:.0f}s)", flush=True)
    print(f"완료 ok={ok} empty={empty} fail={fail} ({time.time()-t0:.0f}s)")


def cmd_status():
    d = load_list()
    n = len([f for f in os.listdir(RAW) if f.startswith("adm_") and f.endswith(".json") and f != "adm_list.json"])
    print(f"목록 {len(d.get('items', {}))}건 / 전체 {d.get('total')} / 상세 원문 {n}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else 30)
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 200,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 6)
    else:
        cmd_status()
