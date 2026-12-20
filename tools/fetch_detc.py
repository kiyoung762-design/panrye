#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 헌법재판소 결정례 수집기 — 국가법령정보센터(law.go.kr) 공개 헌재결정례.

  python3 tools/fetch_detc.py scan [pages]      # 목록 훑기 → data/raw/detc_list.json
  python3 tools/fetch_detc.py fetch [count]     # 상세 원문 수집 → data/raw/detc_<seq>.json (재개 가능)
  python3 tools/fetch_detc.py status            # 수집 현황

- 법제처 Open API(DRF, target=detc)는 OC 인증키(서버 IP 등록)가 있어야 응답하므로,
  기존 판례 수집기와 같은 방식으로 law.go.kr 공개 페이지(detcSc.do / detcInfoP.do)를 직접 받는다.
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

BASE = "https://www.law.go.kr/LSW"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)
LFILE = os.path.join(RAW, "detc_list.json")
LIST_URL = (BASE + "/detcSc.do?menuId=6&subMenuId=43&tabMenuId=212&tabMenuIdx=1"
            "&outmax=100&pg={pg}&query=&query2=&jdgClsCd=&edRltCd=&lsBasicDts=")
DET_URL = BASE + "/detcInfoP.do?detcSeq={seq}"
SRC_URL = "https://www.law.go.kr/LSW/detcInfoP.do?detcSeq={seq}"


def get(url, tries=3, sleep=0.6, timeout=45):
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


BRACKET_RE = re.compile(r"\[\s*([^\]]*?)\s+(\d{4}[가-힣]{1,3}\d+)\s*,\s*"
                        r"(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.)\s*(?:,\s*([^\]]*?))?\s*\]\s*$")


def norm_date(s):
    m = re.match(r"\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*$", s or "")
    if not m:
        m2 = re.match(r"\s*(\d{4})(\d{2})(\d{2})\s*$", s or "")
        return (m2.group(1) + "-" + m2.group(2) + "-" + m2.group(3)) if m2 else ""
    return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))


def parse_list_page(h):
    """detcSc.do 목록 HTML → [{seq, name, panel, case_no, date, result, summary}]"""
    out = {}
    for blk in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", h):
        m = re.search(r"detcView\('(\d+)'", blk)
        if not m:
            continue
        seq = m.group(1)
        txt = re.sub(r"\s+", " ", html.unescape(strip_tags(blk))).strip()
        if not txt:
            continue
        cur = out.setdefault(seq, {"seq": seq, "name": "", "panel": "", "case_no": "",
                                   "date": "", "result": "", "summary": ""})
        if "[" in txt and BRACKET_RE.search(txt) and not cur["name"]:
            mm = BRACKET_RE.search(txt)
            nm = txt[:mm.start()].strip()
            nm = re.sub(r"^[\d,]+\s+", "", nm)        # 앞 행번호 제거
            cur["name"] = nm.strip()
            cur["panel"] = mm.group(1).strip()
            cur["case_no"] = mm.group(2).strip()
            cur["date"] = norm_date(mm.group(3))
            cur["result"] = (mm.group(4) or "").strip()
        else:
            # 요약정보 행 (사건개요 발췌)
            if not cur["summary"]:
                cur["summary"] = re.sub(r"^\d+\.\s*", "", txt).strip()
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
            tot = re.search(r"총\s*<span>([\d,]+)</span>건", h)
            rows = parse_list_page(h)
            return pg, (int(tot.group(1).replace(",", "")) if tot else 0), rows, None
        except Exception as e:  # noqa: BLE001
            return pg, 0, [], str(e)

    with ThreadPoolExecutor(max_workers=6) as ex:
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
    save_list(d)
    ds = sorted(x["date"] for x in d["items"].values() if x.get("date"))
    print(f"누적 목록 {len(d['items'])}건 (전체 {d.get('total')}건) · 날짜 {ds[0] if ds else '-'} ~ {ds[-1] if ds else '-'}")


def parse_detail(seq, h):
    """detcInfoP.do HTML → 원문 필드"""
    def hid(name):
        m = re.search(r'id="%s"[^>]*value="([^"]*)"' % name, h) or \
            re.search(r'name="%s"[^>]*value="([^"]*)"' % name, h)
        return html.unescape(m.group(1)).strip() if m else ""

    name = hid("detcNm")
    case_no = hid("detcNo")
    ed = hid("edYd")
    if not name:
        m = re.search(r"(?is)<div id=\"conTop\".*?<h2>(.*?)</h2>", h)
        if m:
            name = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    if not case_no:
        m = re.search(r"\[[^\]]*?(\d{4}[가-힣]{1,3}\d+)\s*,", h)
        if m:
            case_no = m.group(1)
    # 본문 영역
    body = h
    m = re.search(r'(?is)<div class="pgroup conScroll"[^>]*id="conScroll02"[^>]*>(.*?)(?:<div class="btn|<!--\s*view|</div>\s*</div>\s*</div>)', h)
    if m:
        body = m.group(1)
    # h4 섹션 분리: <h4 id="sa">【판시사항】</h4> ...
    secs = {}
    parts = re.split(r'(?is)<h4[^>]*id="(sa|yo|toJo|conLsJo|conPrec|jun)"[^>]*>', body)
    for i in range(1, len(parts) - 1, 2):
        sid, chunk = parts[i], parts[i + 1]
        txt = strip_tags(chunk)
        txt = re.sub(r"\n{2,}", "\n", txt).strip()
        secs[sid] = txt

    issues = secs.get("sa", "")
    holding = secs.get("yo", "")
    jun = secs.get("jun", "")
    tojo = secs.get("toJo", "")
    conls = secs.get("conLsJo", "")
    conprec = secs.get("conPrec", "")

    def between(text, a, b=None):
        if b:
            mm = re.search(r"[【\[]\s*" + a + r"\s*[】\]〕]?\s*(.*?)(?=[【\[]\s*" + b + r"\s*[】\]〕]?|$)", text, re.S)
        else:
            mm = re.search(r"[【\[]\s*" + a + r"\s*[】\]〕]?\s*(.*)$", text, re.S)
        return mm.group(1).strip() if mm else ""

    def nojunk(t):
        return re.split(r"첨부\s*파일\s*다운로드|첨부파일\s*다운로드", t or "")[0].strip()

    jun = nojunk(jun)
    order = nojunk(between(jun, "주\\s*문", "이\\s*유"))
    reason = nojunk(between(jun, "이\\s*유"))
    return {
        "issues": issues,
        "holding": holding,
        "tojo": tojo,
        "conls": conls,
        "conprec": conprec,
        "jun": jun,
        "order": order,
        "reason": reason,
        "name": name,
        "case_no": case_no,
        "edYd": ed,
    }


def cmd_fetch(count, workers=6, panel="전원"):
    d = load_list()
    items = list(d["items"].values())
    for x in items:
        ds = str(x.get("date", ""))
        p = ds.split("-")
        if len(p) == 3:
            x["date"] = "%s-%02d-%02d" % (p[0], int(p[1]), int(p[2]))
    # 헌법재판소 전원재판부 결정 위주 — 지정재판부 단순 각하(심리 없이 각하)는 대량이라 뺀다
    if panel == "전원":
        items = [x for x in items if "지정재판부" not in (x.get("panel") or "")]
    # 최신순(선고일 내림차순)
    items.sort(key=lambda x: (x.get("date", ""), x.get("seq", "")), reverse=True)

    def have(seq):
        p = os.path.join(RAW, f"detc_{seq}.json")
        return os.path.exists(p) and os.path.getsize(p) > 300

    todo = [x for x in items if not have(x["seq"])]
    print(f"상세 수집 대상 {len(todo)}건 중 이번에 {count}건 (이미 있음 {len(items) - len(todo)}건)", flush=True)
    todo = todo[:count]

    def job(it):
        seq = it["seq"]
        try:
            h = get(DET_URL.format(seq=seq))
            det = parse_detail(seq, h)
            if not det["name"] or not (det["jun"] or det["issues"] or det["holding"]):
                return seq, "empty"
            fulltxt = det["jun"] or ""
            if det["issues"] and "【판시사항】" not in det["issues"]:
                iss = "【판시사항】 " + det["issues"]
            else:
                iss = det["issues"]
            if det["holding"] and "【결정요지】" not in det["holding"]:
                hold = "【결정요지】 " + det["holding"]
            else:
                hold = det["holding"]
            rec = {
                "seq": "d" + seq,
                "detc_seq": seq,
                "category": "",
                "src": SRC_URL.format(seq=seq),
                "case_name": det["name"] or re.sub(r"^[\d,]+\s+", "", it.get("name") or ""),
                "case_no": it.get("case_no") or det["case_no"],
                "date": (it.get("date", "") or "").replace("-", "") or det["edYd"],
                "header": "[%s %s, %s, %s]" % (
                    it.get("panel", ""), it.get("case_no", det["case_no"]),
                    it.get("date", ""), it.get("result", "")),
                "panel": it.get("panel", ""),
                "result": it.get("result", ""),
                "issues": nojunk(iss),
                "holding": nojunk(hold),
                "tojo": det["tojo"],
                "conls": det["conls"],
                "conprec": det["conprec"],
                "order": det["order"],
                "reason": det["reason"],
                "full": det["jun"],
            }
            if not rec["date"] and det["edYd"]:
                e = det["edYd"]
                rec["date"] = e
            json.dump(rec, open(os.path.join(RAW, f"detc_{seq}.json"), "w", encoding="utf-8"),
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
    n = len([f for f in os.listdir(RAW) if f.startswith("detc_") and f.endswith(".json") and f != "detc_list.json"])
    print(f"목록 {len(d.get('items', {}))}건 / 전체 {d.get('total')} / 상세 원문 {n}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else 30)
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 200,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 6,
                  sys.argv[4] if len(sys.argv) > 4 else "전원")
    else:
        cmd_status()
