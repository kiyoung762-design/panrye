#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 개인정보 분쟁조정 사례 수집기 — 개인정보보호위원회 개인정보분쟁조정위원회 공개 사례 게시판(kopico.go.kr).

  python3 tools/fetch_pipc.py scan [pages]            # 목록 훑기 → data/raw/pipc_list.json
  python3 tools/fetch_pipc.py fetch [count] [workers] # 상세 원문 수집 → data/raw/pipc_<seq>.json (재개 가능)
  python3 tools/fetch_pipc.py status                  # 수집 현황

- 원천: kopico.go.kr/mng/exammngMain.do 「분쟁조정 사례」 게시판(전체 771건, 조정결정사례)
- 상세: /mng/exammngDetail.do (POST seq_num) — 제목·연도·조정결정 구분·침해유형과
  ❍ 사건개요 · ❍ 위원회 판단 본문을 그대로 뽑는다.
- 가짜 사례는 만들지 않는다. 모든 값은 kopico.go.kr 응답에서 그대로 뽑아 쓴다.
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

BASE = "https://kopico.go.kr"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)
LFILE = os.path.join(RAW, "pipc_list.json")
LIST_URL = BASE + "/mng/exammngList.do"
DET_URL = BASE + "/mng/exammngDetail.do"
SRC_URL = BASE + "/mng/exammngMain.do#AC=/mng/exammngDetail.do?seq_no={seq}&VA=content"
PAGE_UNIT = 10


def post(url, data, tries=3, sleep=0.7, timeout=45):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "User-Agent": UA,
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": "https://kopico.go.kr/mng/exammngMain.do",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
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


def parse_list_page(h):
    out = []
    for blk in re.findall(r"(?is)<tr[^>]*num='(\d+)'[^>]*>(.*?)</tr>", h):
        num = blk[0]
        tds = [re.sub(r"\s+", " ", html.unescape(strip_tags(x))).strip()
               for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", blk[1])]
        if len(tds) < 6:
            continue
        # 번호, 연도, 조정결정 구분, 침해유형, 제목, 조회수
        out.append({"seq": num, "no": tds[0], "year": tds[1], "kind": tds[2],
                    "violation": tds[3], "name": tds[4], "views": tds[5]})
    return out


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
            h = post(LIST_URL, {"pageIndex": pg, "pageUnit": PAGE_UNIT,
                                "firstIndex": (pg - 1) * PAGE_UNIT,
                                "lastIndex": pg * PAGE_UNIT, "pagingEnable": 1})
            tot = re.search(r'class="count">([\d,]+)</span>', h)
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


def parse_detail(seq, h):
    def field(label):
        m = re.search(r"(?is)<strong>\s*" + label + r"\s*</strong>\s*<span>(.*?)</span>", h)
        return re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip() if m else ""
    m = re.search(r'(?is)<h4 class="view_tit">(.*?)</h4>', h)
    name = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip() if m else ""
    year = field("연도")
    kind = field("조정결정 구분")
    violation = field("침해유형")
    m = re.search(r'(?is)<div class="detail_cont[^"]*">(.*?)</div>', h)
    body = strip_tags(m.group(1)) if m else ""
    body = body.replace("\r", "")
    body = re.sub(r"\n{2,}", "\n", body).strip()
    # ❍ 사건개요 / ❍ 위원회 판단 — 공백·기호가 문서마다 달라(❍/○/o) 머리표로 찾는다
    i1 = re.search(r"(?:❍|○|o)\s*사건\s*개요\s*[:：]?", body)
    i2 = re.search(r"(?:❍|○|o)\s*위원회\s*판단\s*[:：]?\s*", body)
    synopsis = ""
    judgment = ""
    result = ""
    if i1:
        end = i2.start() if i2 and i2.start() > i1.end() else len(body)
        synopsis = body[i1.end():end].strip()
    if i2:
        tail = body[i2.end():]
        nl = tail.find("\n")
        if nl >= 0:
            result = tail[:nl].strip()
            judgment = tail[nl + 1:].strip()
        else:
            result = tail.strip()
    if not synopsis and not judgment:
        judgment = body
    files = re.findall(r"_command\[ExamMng\.atchFileDownProc\([^)]*\)\]\">(.*?)</a>", h)
    files = [re.sub(r"\s+", " ", html.unescape(strip_tags(x))).strip() for x in files]
    return {
        "seq": seq,
        "name": name,
        "year": year,
        "kind": kind,
        "violation": violation,
        "synopsis": synopsis,
        "judgment": judgment,
        "result": result,
        "text": body,
        "files": files,
        "src": SRC_URL.format(seq=seq),
        "org": "개인정보분쟁조정위원회",
        "date": year,
    }


def get_bytes(url, tries=3, sleep=0.7, timeout=60):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": "https://kopico.go.kr/mng/exammngMain.do",
    })
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"fetch failed: {url} ({last})")


def pdf_text_and_sections(data):
    """첨부 PDF 결정문 → 본문과 사건명·결정일자·주문·신청취지·이유"""
    import fitz  # PyMuPDF
    doc = fitz.open(stream=data, filetype="pdf")
    t = "\n".join(p.get_text() for p in doc)
    t = t.replace("\r", "").strip()

    def sec(start_pat, stops):
        m = re.search(start_pat, t)
        if not m:
            return ""
        rest = t[m.end():]
        cut = len(rest)
        for sp in stops:
            mm = re.search(sp, rest)
            if mm and mm.start() < cut:
                cut = mm.start()
        return rest[:cut].strip()

    nm = ""
    m = re.search(r"사건명\s*[:：]\s*([^\n]+(?:\n(?![□\[])[^\n]+)*)", t)
    if m:
        nm = re.sub(r"\s+", " ", m.group(1)).strip()
    dt = ""
    m = re.search(r"결정\s*일자\s*[:：]\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})", t)
    if m:
        dt = "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
    order = sec(r"[□■]\s*주문\s*\n", [r"[□■]\s*(?:신청취지|청구취지|이유)"])
    claim = sec(r"[□■]\s*(?:신청취지|청구취지)\s*\n", [r"[□■]\s*(?:주문|이유)"])
    reason = sec(r"[□■]\s*이유\s*\n", [])
    return t, nm, dt, order, claim, reason


def cmd_detail(seq):
    path = os.path.join(RAW, f"pipc_{seq}.json")
    if os.path.exists(path) and os.path.getsize(path) > 200:
        return
    try:
        h = post(DET_URL, {"seq_num": seq, "pageIndex": 1, "pageUnit": PAGE_UNIT})
        d = parse_detail(seq, h)
        if len(d["text"]) < 60:
            m = re.search(r"atchFileDownProc\(\s*(FIL_[^,\s]+)\s*,\s*(\d+)\s*\)", h)
            if not m:
                return
            url = BASE + "/mng/atchFileDownProc.do?atch_file_id=" + m.group(1) + "&file_sn=" + m.group(2)
            data = get_bytes(url)
            if not data[:5].startswith(b"%PDF"):
                return
            t, nm, dt, order, claim, reason = pdf_text_and_sections(data)
            if len(t) < 60:
                return
            d["text"] = t
            d["judgment"] = reason or t
            d["synopsis"] = (reason[:800] if reason else "")
            d["result"] = re.sub(r"\s+", " ", (order.split("\n")[0] if order else "")).strip()[:200]
            d["pdf"] = True
            if nm:
                d["name"] = nm
            if dt:
                d["date"] = dt
                d["year"] = dt[:4]
        if len(d["text"]) < 60:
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
    items = list(d["items"].values())
    todo = []
    for it in items:
        seq = it["seq"]
        path = os.path.join(RAW, f"pipc_{seq}.json")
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
    got = len([f for f in os.listdir(RAW) if f.startswith("pipc_") and f != "pipc_list.json"])
    print(f"완료 {done}건 · 원문 {got}건 · {time.time() - t0:.0f}s")


def cmd_status():
    got = len([f for f in os.listdir(RAW) if f.startswith("pipc_") and f != "pipc_list.json"])
    d = load_list()
    print(f"목록 {len(d.get('items') or {})}건 (전체 {d.get('total')}건, {len(d.get('pages_done') or [])}쪽) · 원문 {got}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else 78)
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 500,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 4)
    else:
        cmd_status()
