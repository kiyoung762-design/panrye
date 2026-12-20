#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 1·2심(하급심) 판례 수집기 — 국가법령정보센터(law.go.kr) 공개 판례.

  python3 tools/fetch_low.py totals                 # 법원별 하급심 판례 수 → data/raw/low_court_totals.json
  python3 tools/fetch_low.py scan [법원명,...|all]   # 법원별 목록 훑기 → data/raw/low_list.json (재개 가능)
  python3 tools/fetch_low.py select [limit]         # 전국 골고루 1·2심 대상 선별 → data/raw/low_targets.json
  python3 tools/fetch_low.py fetch [count] [workers] # 상세 원문 수집 → data/raw/low_<seq>.json (재개 가능)
  python3 tools/fetch_low.py status                 # 수집 현황

- 원천: law.go.kr 판례 검색(precSc.do)의 하급심 필터 curtKnd=400202 + 법원명 curtNm=<법원명>
  상세: precInfoP.do?precSeq=<seq>&viewCls=precInfoP
- 가짜 판례는 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 뽑아 쓴다.
- 대법원 판례(curtKnd=400201)는 기존 수집기(fetch_prec·expand·deep_*)가 맡고, 이 수집기는
  하급심(1심: 지방·행정·가정·회생법원 및 지원 / 2심: 고등법원·특허법원)만 모은다.
"""
import html as htmlmod
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://www.law.go.kr/LSW"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)

TOT_FILE = os.path.join(RAW, "low_court_totals.json")
LIST_FILE = os.path.join(RAW, "low_list.json")
DONE_FILE = os.path.join(RAW, "low_scan_done.json")
TARGET_FILE = os.path.join(RAW, "low_targets.json")
FAIL_FILE = os.path.join(RAW, "low_fail.json")
OUTMAX = 90
CURTKND = "400202"          # 하급심
# 제외: 대법원(3심, 기존 수집)·군사법원·해양안전심판원
EXCL_KW = ("군사", "해양안전심판원", "대법원")
SEOUL_HIGH = "서울고등법원"

_lock = threading.Lock()


def get(url, tries=3, timeout=45):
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
            time.sleep(1.0 * (i + 1))
    raise RuntimeError(f"fetch failed: {url} ({last})")


def strip_tags(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>", "\n", h)
    h = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|td|th)>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    h = htmlmod.unescape(h).replace("\xa0", " ")
    h = re.sub(r"[ \t]+", " ", h)
    h = re.sub(r"\n\s*\n+", "\n", h)
    return h.strip()


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def eligible(court):
    return bool(court) and not any(k in court for k in EXCL_KW)


def short_court(c):
    """검색의 법원명(curtNm, 공식 정식명) → 앱에서 쓰는 짧은 법원명.
    예: 서울고등법원 → 서울고법, 서울고등법원인천재판부 → 서울고법(인천),
        서울중앙지방법원 → 서울중앙지법, 서울행정법원 → 서울행법, 서울가법 → 서울가정법원."""
    c = re.sub(r"\s+", "", c or "")
    c = c.replace("고등법원", "고법").replace("지방법원", "지법").replace("행정법원", "행법")
    c = c.replace("가법", "가정법원")
    m = re.match(r"^(.*?고법)(.+?)재판부$", c)
    if m:
        c = f"{m.group(1)}({m.group(2)})"
    return c


def hdr_court(header):
    h = (header or "").strip("[] ")
    m = re.match(r"^(.*?)\s+\d{4}\.", h)
    return m.group(1).strip() if m else ""


def reconcile_court(rec):
    """검색 법원명(court_search)과 상세 머리글의 법원이 다르면 상세를 기준으로 한다.
    (재판부 표기는 검색 법원명이 더 자세하므로 그대로 둔다.)"""
    sc = short_court(rec.get("court_search") or "")
    hc = short_court(hdr_court(rec.get("header") or ""))
    if not hc:
        rec["court"] = sc
        return rec
    base = re.sub(r"\(.*\)$", "", sc)
    if hc == sc or hc == base:
        rec["court"] = sc
    else:
        rec["court"] = hc
    return rec


# ── 법원 목록·건수 ─────────────────────────────────────────────
def cmd_totals():
    h = get(BASE + "/precSc.do?menuId=6&subMenuId=44&tabMenuId=213")
    m = re.search(r'(?is)<select id="curtNm".*?</select>', h)
    opts = [v for v, _t in re.findall(
        r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', m.group(0), re.S) if v]
    res = {}
    for i, c in enumerate(opts):
        if not eligible(c):
            continue
        url = (BASE + "/precSc.do?menuId=6&subMenuId=44&tabMenuId=213&query=&pg=1&outmax=10"
               f"&curtKnd={CURTKND}&curtNm={urllib.parse.quote(c)}")
        try:
            hh = get(url)
            mm = re.search(r'<div class="listTop v4">.*?총\s*<span>([\d,]+)</span>건', hh, re.S)
            res[c] = int(mm.group(1).replace(",", "")) if mm else 0
        except Exception as e:  # noqa: BLE001
            print("  !", c, e)
            res[c] = -1
        print(f"  {c:28s} {res[c]:5d}", flush=True)
        time.sleep(0.25)
    json.dump(res, open(TOT_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("courts", len(res), "total", sum(v for v in res.values() if v > 0))


# ── 목록 훑기 ────────────────────────────────────────────────
ROW_RE = re.compile(r"(?is)<tr[^>]*>(.*?)</tr>")
SEQ_RE = re.compile(r"precView\('(\d+)'")
DATE_RE = re.compile(r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.")
CASENO_RE = re.compile(r"(\d{2,4}[가-힣]{1,3}\d+)")


def parse_list_page(h):
    """precSc.do 목록 HTML → [{seq,title,snippet,date,case_no}] (제목행+요지행 합침)"""
    out = {}
    for blk in ROW_RE.findall(h):
        m = SEQ_RE.search(blk)
        if not m:
            continue
        seq = m.group(1)
        txt = clean(strip_tags(blk))
        txt = re.sub(r"^\d{1,3}\s+", "", txt)
        if not txt:
            continue
        is_excerpt = '<p class="tx"' in blk
        cur = out.setdefault(seq, {"seq": seq, "title": "", "snippet": ""})
        if is_excerpt:
            cur["snippet"] = cur["snippet"] or txt
        else:
            cur["title"] = cur["title"] or txt
    rows = []
    for r in out.values():
        if not r["title"]:
            continue
        dm = DATE_RE.search(r["title"])
        date = ""
        if dm:
            date = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
        # 대괄호 안의 사건번호
        br = re.search(r"\[([^\[\]]+)\]\s*$", r["title"])
        inside = br.group(1) if br else r["title"]
        cm = CASENO_RE.search(inside)
        rows.append({
            "seq": r["seq"], "title": r["title"], "snippet": r["snippet"],
            "date": date, "case_no": cm.group(1) if cm else "",
        })
    return rows


def load_json(path, default):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return default


def cmd_scan(argv):
    totals = load_json(TOT_FILE, {})
    if not totals:
        print("먼저 totals 를 실행하세요")
        return
    which = argv[0] if argv else "all"
    courts = [c for c, n in totals.items() if n > 0 and eligible(c)]
    if which != "all":
        want = set(which.split(","))
        courts = [c for c in courts if c in want]
    lst = load_json(LIST_FILE, {})
    done = set(load_json(DONE_FILE, []))

    flush_lock = threading.Lock()

    def flush():
        with flush_lock:
            tmp1 = LIST_FILE + ".tmp"
            json.dump(lst, open(tmp1, "w", encoding="utf-8"), ensure_ascii=False)
            os.replace(tmp1, LIST_FILE)
            tmp2 = DONE_FILE + ".tmp"
            json.dump(sorted(done), open(tmp2, "w", encoding="utf-8"))
            os.replace(tmp2, DONE_FILE)

    def scan_one(c):
        total = totals[c]
        pages = (total + OUTMAX - 1) // OUTMAX
        got = []
        for pg in range(1, pages + 1):
            key = f"{c}:{pg}"
            if key in done:
                continue
            url = (BASE + "/precSc.do?menuId=6&subMenuId=44&tabMenuId=213"
                   f"&query=&pg={pg}&outmax={OUTMAX}&curtKnd={CURTKND}"
                   f"&curtNm={urllib.parse.quote(c)}")
            try:
                hh = get(url)
                rows = parse_list_page(hh)
            except Exception as e:  # noqa: BLE001
                print("  !", c, pg, e, flush=True)
                continue
            got.extend(rows)
            with _lock:
                done.add(key)
            time.sleep(0.12)
        with _lock:
            prev = {r["seq"]: r for r in lst.get(c, [])}
            for r in got:
                prev.setdefault(r["seq"], r)
            lst[c] = list(prev.values())
        print(f"  {c:28s} pages={pages:3d} rows={len(lst[c]):5d} (total {total})", flush=True)
        flush()

    # 페이지가 많은 법원(서울고법 등)부터 먼저 처리
    courts.sort(key=lambda c: ((totals[c] + OUTMAX - 1) // OUTMAX), reverse=True)
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(scan_one, courts))
    flush()
    alln = sum(len(v) for v in lst.values())
    print("courts", len(lst), "rows", alln, "pages done", len(done))


# ── 대상 선별 ────────────────────────────────────────────────
def cmd_select(argv):
    limit = int(argv[0]) if argv else 25000
    lst = load_json(LIST_FILE, {})
    idx = json.load(open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8"))
    old_ids = {str(r[0]) for r in idx["items"]}
    old_raw = set()
    for fn in os.listdir(RAW):
        if fn.startswith("prec_") and fn.endswith(".json"):
            old_raw.add(fn[5:-5])
    banned = old_ids | old_raw

    rows = []
    for c, rs in lst.items():
        if not eligible(c):
            continue
        for r in rs:
            if r["seq"] in banned:
                continue
            rows.append(dict(r, court_search=c))
    # seq 중복 제거
    uniq = {}
    for r in rows:
        uniq.setdefault(r["seq"], r)
    rows = list(uniq.values())
    # 서울고등법원은 최신순으로 일부만 (전국 법원·심급 골고루 + 1회 배치 상한)
    seoul = sorted([r for r in rows if r["court_search"] == SEOUL_HIGH],
                   key=lambda r: (r["date"] or "", int(r["seq"])), reverse=True)
    rest = [r for r in rows if r["court_search"] != SEOUL_HIGH]
    budget = max(0, limit - len(rest))
    picked = rest + seoul[:budget]
    picked.sort(key=lambda r: (r["date"] or "", int(r["seq"])), reverse=True)
    json.dump(picked, open(TARGET_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    print("targets", len(picked), "limit", limit,
          "서울고법 picked", min(budget, len(seoul)), "of", len(seoul),
          "rest", len(rest), "total_candidates", len(rows))


# ── 상세 수집 ────────────────────────────────────────────────
def hidden(h, name_id, attr="name"):
    m = re.search(rf'(?is)<input[^>]*{attr}="{name_id}"[^>]*value="([^"]*)"', h)
    return htmlmod.unescape(m.group(1)).strip() if m else ""


def section(h, prefix, seq):
    start_tag = re.search(rf'(?is)<h4[^>]*id="{prefix}-{seq}"[^>]*>', h)
    if not start_tag:
        # 같은 인스턴스 하나뿐이면 그 섹션을 쓴다
        ids = re.findall(rf'(?is)<h4[^>]*id="{prefix}-(\d+)"', h)
        if len(set(ids)) == 1:
            start_tag = re.search(rf'(?is)<h4[^>]*id="{prefix}-{ids[0]}"[^>]*>', h)
        if not start_tag:
            return ""
    start = start_tag.end()
    nxt = re.search(r"(?is)<h4[^>]*id=\"[a-zA-Z]+-\d+\"", h[start:])
    end = start + nxt.start() if nxt else len(h)
    return strip_tags(h[start:end])


def parse_detail(h, seq):
    case_name = hidden(h, "precNm")
    case_no = hidden(h, "precNo")
    ymd = hidden(h, "precYd")
    if re.match(r"^\d{8}$", ymd):
        y = int(ymd[:4])
        if y > 3000:            # 단기(檀紀) 연도 → 서기 (4286 → 1953)
            y -= 2333
        date = f"{y:04d}-{ymd[4:6]}-{ymd[6:]}"
    else:
        date = ymd
    m = re.search(r'(?is)<div class="ct_sub">\s*<span>(.*?)</span>', h)
    span = clean(strip_tags(m.group(1))) if m else ""
    # span 은 "[A] [B] [C]" 또는 사건번호 안에 대괄호가 든 한 덩어리일 수 있다.
    s = span.strip()
    inner = s[1:-1] if (s.startswith("[") and s.endswith("]")) else s
    brackets = [p.strip() for p in re.split(r"\]\s*\[", inner) if p.strip()]
    case_no = re.sub(r"^\(?\[", "", case_no)
    case_no = re.sub(r"\]\)?(\(분리\))?$", "", case_no).strip()
    header_in = ""
    # 같은 사건의 1·2·3심이 한 페이지에 함께 실린 경우(심급별 h4 yo-<seq>/jun-<seq>)
    # 이 seq의 사건번호 + 선고일이 둘 다 맞는 대괄호를 먼저 고른다.
    def _bdate(b):
        dm = DATE_RE.search(b)
        if not dm:
            return ""
        y = int(dm.group(1))
        if y > 3000:
            y -= 2333
        return f"{y:04d}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
    for b in brackets:
        if case_no and case_no in b and (not date or _bdate(b) == date):
            header_in = b
            break
    if not header_in:
        for b in brackets:
            if case_no and case_no in b:
                header_in = b
                break
    if not header_in:
        for b in brackets:
            if date and _bdate(b) == date:
                header_in = b
                break
    if not header_in and brackets:
        # 날짜·사건번호가 맞는 대괄호가 없으면 첫 대괄호(대법원일 수 있음) 대신
        # 사건번호 뒤 '선고' 또는 '판결'이 있는 것
        for b in brackets:
            if "선고" in b or "판결" in b:
                header_in = b
                break
        if not header_in:
            header_in = brackets[0]
    header = f"[{header_in}]" if header_in else ""
    kind = ""
    if "심판" in header_in:
        kind = "심판"
    elif "결정" in header_in or re.search(r"\s자\s", header_in):
        kind = "결정"
    elif "판결" in header_in:
        kind = "판결"

    issues = section(h, "sa", seq)
    holding = section(h, "yo", seq)
    ref_law = section(h, "conLsJo", seq) or section(h, "conJo", seq)
    full = section(h, "jun", seq)
    return {
        "seq": str(seq),
        "low": True,
        "case_name": case_name,
        "case_no": case_no,
        "date": date,
        "kind": kind,
        "header": header,
        "span": span,
        "issues": issues,
        "holding": holding,
        "ref_law": ref_law,
        "full": full,
        "src": f"https://www.law.go.kr/LSW/precInfoP.do?precSeq={seq}&viewCls=precInfoP",
    }


def cmd_fetch(argv):
    count = int(argv[0]) if argv else 200
    workers = int(argv[1]) if len(argv) > 1 else 6
    deadline = float(argv[2]) if len(argv) > 2 else 250.0
    targets = load_json(TARGET_FILE, [])
    if not targets:
        print("먼저 select 를 실행하세요")
        return
    todo = []
    for t in targets:
        out = os.path.join(RAW, f"low_{t['seq']}.json")
        if not os.path.exists(out):
            todo.append(t)
    print("todo", len(todo), "of", len(targets), "batch", count, "workers", workers, flush=True)
    fails = load_json(FAIL_FILE, {})
    t0 = time.time()

    def job(t):
        seq = t["seq"]
        if time.time() - t0 > deadline:
            return seq, "__timeout__"
        url = BASE + f"/precInfoP.do?precSeq={seq}&viewCls=precInfoP"
        try:
            h = get(url)
            rec = parse_detail(h, seq)
            if not rec["case_no"] and not rec["case_name"]:
                raise RuntimeError("empty detail")
            rec["court"] = short_court(t.get("court_search") or "")
            rec["court_search"] = t.get("court_search") or ""
            reconcile_court(rec)
            with open(os.path.join(RAW, f"low_{seq}.json"), "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False)
            return seq, None
        except Exception as e:  # noqa: BLE001
            return seq, str(e)

    batch = todo[:count]
    done = 0
    err = 0
    skipped = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for seq, e in ex.map(job, batch):
            if e == "__timeout__":
                skipped += 1
            elif e:
                err += 1
                fails[seq] = e
            else:
                done += 1
                fails.pop(seq, None)
            if (done + err) % 200 == 0 and (done + err) > 0 and skipped == 0:
                print(f"  progress {done+err}/{len(batch)} ok={done} err={err}", flush=True)
    json.dump(fails, open(FAIL_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    print("batch done ok", done, "err", err, "skipped", skipped,
          "remaining", len(todo) - done, "elapsed", round(time.time() - t0, 1), flush=True)


def cmd_status():
    targets = load_json(TARGET_FILE, [])
    have = 0
    for t in targets:
        if os.path.exists(os.path.join(RAW, f"low_{t['seq']}.json")):
            have += 1
    print("targets", len(targets), "fetched", have, "remaining", len(targets) - have)


def cmd_backfill():
    """이미 받은 low_<seq>.json 에 court(짧은 법원명)·court_search 를 채우고 법원명을 맞춘다."""
    targets = load_json(TARGET_FILE, [])
    m = {t["seq"]: t for t in targets}
    n = 0
    for seq, t in m.items():
        p = os.path.join(RAW, f"low_{seq}.json")
        if not os.path.exists(p):
            continue
        r = json.load(open(p, encoding="utf-8"))
        old = (r.get("court"), r.get("court_search"))
        if not r.get("court_search"):
            r["court_search"] = t.get("court_search") or ""
        reconcile_court(r)
        if (r.get("court"), r.get("court_search")) != old:
            json.dump(r, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            n += 1
    print("backfilled", n)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "totals":
        cmd_totals()
    elif cmd == "scan":
        cmd_scan(sys.argv[2:])
    elif cmd == "select":
        cmd_select(sys.argv[2:])
    elif cmd == "fetch":
        cmd_fetch(sys.argv[2:])
    elif cmd == "status":
        cmd_status()
    elif cmd == "backfill":
        cmd_backfill()
    elif cmd == "refetch":
        # python3 tools/fetch_low.py refetch <seq> [,<seq>...]  — 지정한 건만 다시 받는다
        targets = {t["seq"]: t for t in load_json(TARGET_FILE, [])}
        for seq in (sys.argv[2] if len(sys.argv) > 2 else "").split(","):
            seq = seq.strip()
            if not seq:
                continue
            t = targets.get(seq) or {"seq": seq, "court_search": ""}
            h = get(BASE + f"/precInfoP.do?precSeq={seq}&viewCls=precInfoP")
            rec = parse_detail(h, seq)
            rec["court"] = short_court(t.get("court_search") or "")
            rec["court_search"] = t.get("court_search") or ""
            reconcile_court(rec)
            json.dump(rec, open(os.path.join(RAW, f"low_{seq}.json"), "w", encoding="utf-8"), ensure_ascii=False)
            print("refetched", seq, rec["court"], rec["header"][:80], rec["case_no"], rec["date"])
    else:
        print(__doc__)
