#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 법제처 법령해석례 수집기 — 국가법령정보센터(law.go.kr) 공개 법령해석례.

  python3 tools/fetch_expc.py scan [pages]            # 목록 훑기 → data/raw/expc_list.json (기본 100쪽 전부)
  python3 tools/fetch_expc.py fetch [count] [workers] # 상세 원문 수집 → data/raw/expc_<seq>.json (재개 가능)
  python3 tools/fetch_expc.py status                  # 수집 현황

- 원천: law.go.kr 법제처해석례 목록(expcSc.do?menuId=7&subMenuId=51&tabMenuId=237, 해석일자 내림차순, outmax=100)
  전체 9,009건.
- 상세: LSW/expcInfoP.do?expcSeq=<seq> — 머리(법제처 안건번호, 해석일자, 요청기관)와
  【질의요지】【회답】【이유】 원문을 그대로 뽑는다. 【법제처 법령해석의 효력 등에 대한 안내】는
  모든 문서에 똑같이 붙는 안내문이라 뺀다.
- 가짜 해석례는 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 뽑아 쓴다.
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
LFILE = os.path.join(RAW, "expc_list.json")
LIST_URL = (BASE + "/LSW/expcSc.do?menuId=7&subMenuId=51&tabMenuId=237"
            "&outmax=100&selSort=30desc&pg={pg}")
DET_URL = BASE + "/LSW/expcInfoP.do?expcSeq={seq}&subMenuId=51&tabMenuId=237"
SRC_URL = "https://www.law.go.kr/LSW/expcInfoP.do?expcSeq={seq}"


def get(url, tries=3, sleep=0.8, timeout=45):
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
            time.sleep(1.3 * (i + 1))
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


# [법제처 26-0840, 2026. 12. 17., 교육부]  /  구형: [법제처 12-0456, 2012. 8. 20., 국토해양부]
HEAD_RE = re.compile(r"\[\s*([^\[\]]+?)\s+([^,\]]+),\s*(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.?)\s*(?:,\s*([^\]]*?))?\s*\]\s*$")


def parse_list_page(h):
    """expcSc.do 목록 HTML → [{seq, name, no, date, org, dept}]"""
    out = {}
    for blk in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h):
        m = re.search(r"expcView\('(\d+)'", blk)
        if not m:
            continue
        seq = m.group(1)
        tds = re.findall(r"(?is)<td[^>]*>(.*?)</td>", blk)
        if len(tds) < 5:
            continue
        name = re.sub(r"\s+", " ", html.unescape(strip_tags(tds[1]))).strip()
        rest = [re.sub(r"\s+", " ", html.unescape(strip_tags(x))).strip() for x in tds[2:5]]
        # 안건번호 '법제처 26-0840' → no '26-0840', org '법제처'
        no = rest[0]
        org = ""
        mm = re.match(r"^(.*?)\s+([0-9]{2,4}-[0-9]+(?:-[0-9]+)?)$", no)
        if mm:
            org, no = mm.group(1).strip(), mm.group(2).strip()
        out[seq] = {"seq": seq, "name": name, "no": no, "date": norm_date(rest[1]),
                    "org": org, "dept": rest[2], "summary": ""}
    return list(out.values())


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
    """expcInfoP.do HTML → 안건명·안건번호·해석일자·요청기관과 질의요지·회답·이유 원문"""
    def hid(name):
        m = re.search(r'id="%s"[^>]*value="([^"]*)"' % name, h) or \
            re.search(r'name="%s"[^>]*value="([^"]*)"' % name, h)
        return html.unescape(m.group(1)).strip() if m else ""

    name = hid("expcNm")
    case_no = hid("expcNo")
    date = norm_date(hid("explYd"))
    head = ""
    m = re.search(r'(?is)<div class="ct_sub">\s*<span>\s*\[(.*?)\]\s*</span>', h)
    if m:
        head = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    org, dept = "법제처", ""
    if head:
        hm = HEAD_RE.search("[" + head + "]")
        if hm:
            org = hm.group(1).strip()
            case_no = case_no or hm.group(2).strip()
            date = date or norm_date(hm.group(3))
            dept = (hm.group(4) or "").strip()
    if not name:
        m = re.search(r'(?is)<div id="conTop".*?<h2>(.*?)</h2>', h)
        if m:
            name = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()

    i = h.find('id="conScroll02"')
    j = h.find('id="fExpcSeq"', i)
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

    question = pick("질의요지", "질의의요지", "질의")
    answer = pick("회답", "회답요지")
    reason = pick("이유", "해석이유")
    ref = pick("참조판례", "참고판례")
    # 구형 문서: 【회답】이 h4 가 아니라 '2. 회답' 번호 절로 질의요지 본문에 붙어 있는 경우
    if not answer and question:
        m = re.search(r"(?m)^\s*\d+\.\s*회\s*답\s*$\s*(.*?)(?=\n\s*(?:\d+\.\s*[가-힣]|[【\[]\s*이\s*유)|\Z)", question, re.S)
        if m:
            answer = m.group(1).strip()
            question = question[:m.start()].strip()
    if not answer:
        m = re.search(r"(?m)^\s*\d+\.\s*회\s*답\s*$\s*(.+?)(?=\n\s*\d+\.\s|\Z)", reason or "", re.S)
        if m:
            answer = m.group(1).strip()
            reason = (reason[:m.start()] + reason[m.end():]).strip()
    if not reason and not answer and not question:
        # 구형 문서 대비 — 본문 전체에서 라벨로 한 번 더 찾는다
        whole = strip_tags(body)
        mq = re.search(r"[【\[]\s*질\s*의\s*요\s*지\s*[】\]]\s*(.*?)(?=[【\[]\s*회\s*답\s*[】\]]|$)", whole, re.S)
        ma = re.search(r"[【\[]\s*회\s*답\s*[】\]]\s*(.*?)(?=[【\[]\s*이\s*유\s*[】\]]|$)", whole, re.S)
        mr = re.search(r"[【\[]\s*이\s*유\s*[】\]]\s*(.*)$", whole, re.S)
        question = question or (mq.group(1).strip() if mq else "")
        answer = answer or (ma.group(1).strip() if ma else "")
        reason = reason or (mr.group(1).strip() if mr else "")
    # 【법제처 법령해석의 효력 등에 대한 안내】 등 모든 문서 공통 안내문은 뺀다
    for k in list(secs):
        if "안내" in k or k.startswith("법제처법령해석의효력"):
            secs.pop(k, None)
    return {"name": name, "case_no": case_no, "date": date, "org": org, "dept": dept,
            "question": question, "answer": answer, "reason": reason, "ref_prec": ref}


def cmd_fetch(count, workers=5):
    d = load_list()
    items = list(d["items"].values())
    items.sort(key=lambda x: (x.get("date", ""), x.get("no", ""), x.get("seq", "")), reverse=True)

    def have(seq):
        p = os.path.join(RAW, f"expc_{seq}.json")
        return os.path.exists(p) and os.path.getsize(p) > 300

    todo = [x for x in items if not have(x["seq"])]
    print(f"상세 수집 대상 {len(todo)}건 중 이번에 {count}건 (이미 있음 {len(items) - len(todo)}건)", flush=True)
    todo = todo[:count]

    def job(it):
        seq = it["seq"]
        try:
            h = get(DET_URL.format(seq=seq))
            det = parse_detail(seq, h)
            total_len = len(det["question"]) + len(det["answer"]) + len(det["reason"])
            if not det["name"] or total_len < 120:
                return seq, "empty"
            rec = {
                "id": "expc" + seq,
                "seq": seq,
                "src": SRC_URL.format(seq=seq),
                "name": det["name"] or it.get("name") or "",
                "case_no": det["case_no"] or it.get("no") or "",
                "org": det["org"] or it.get("org") or "법제처",
                "dept": det["dept"] or it.get("dept") or "",
                "date": det["date"] or it.get("date") or "",
                "question": det["question"],
                "answer": det["answer"],
                "reason": det["reason"],
                "ref_prec": det["ref_prec"],
            }
            json.dump(rec, open(os.path.join(RAW, f"expc_{seq}.json"), "w", encoding="utf-8"),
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
    n = len([f for f in os.listdir(RAW) if f.startswith("expc_") and f.endswith(".json") and f != "expc_list.json"])
    print(f"목록 {len(d.get('items', {}))}건 / 전체 {d.get('total')} / 상세 원문 {n}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else 100)
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 200,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 5)
    else:
        cmd_status()
