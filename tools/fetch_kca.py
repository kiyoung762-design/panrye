#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 한국소비자원 소비자분쟁조정위원회 결정사례 수집기 — kca.go.kr 공개 결정사례.

  python3 tools/fetch_kca.py scan [pages]      # 목록 훑기 → data/raw/kca_list.json (탭 분류 포함)
  python3 tools/fetch_kca.py fetch [count] [workers]  # 상세 원문 → data/raw/kca_<seq>.json (재개 가능)
  python3 tools/fetch_kca.py status            # 수집 현황

- 원천: 한국소비자원 소비자분쟁조정위원회 「품목별 분쟁조정결정사례」
  목록  https://www.kca.go.kr/odr/cm/in/exmplBjItem.do   (AJAX: /odr/api/cm/in/exmplBjItem.do, POST)
  상세  https://www.kca.go.kr/odr/cm/cm/boardsDtl.do     (POST brdId=00000007&seq=...)
- 페이지에는 공개 결정문 원문 그대로의 사건개요·당사자주장·판단·결정사항·관련법률이 실려 있다.
- 가짜 사례는 만들지 않는다. 모든 값은 kca.go.kr 응답에서 그대로 뽑아 쓴다.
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

BASE = "https://www.kca.go.kr"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)
LFILE = os.path.join(RAW, "kca_list.json")

BRD_ID = "00000007"
LIST_URL = BASE + "/odr/api/cm/in/exmplBjItem.do"
DET_URL = BASE + "/odr/cm/cm/boardsDtl.do"
SRC_URL = BASE + "/odr/cm/in/exmplBjItem.do"

# 품목 탭 (multiItmSeq 비트값) — 2026-12-20 목록 페이지 기준
TABS = [
    ("1", "식품"), ("2", "보건/의료"), ("4", "주거/시설"), ("8", "가전/생활용품"),
    ("16", "의류/세탁"), ("32", "자동차/기계류"), ("64", "정보통신"), ("128", "금융/보험"),
    ("256", "교육/문화"), ("512", "레저/스포츠"), ("1024", "관광/운송"), ("2048", "기타"),
]


def post(url, data, tries=3, timeout=40, referer="https://www.kca.go.kr/odr/cm/in/exmplBjItem.do"):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "User-Agent": UA,
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": referer,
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
    s = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|td|th)>", "\n", s)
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
    return {"pages_done": [], "total": 0, "items": {}, "cats": {}, "cats_done": []}


def save_list(d):
    json.dump(d, open(LFILE, "w", encoding="utf-8"), ensure_ascii=False)


ROW_RE = re.compile(
    r'<td class="al_n">\s*(\d+)\s*</td>.*?'
    r'fn_view_bbd\(&quot;(\d+)&quot;,\s*&quot;(\d+)&quot;\)">\s*(.*?)</a>',
    re.S)


def parse_list(h):
    tot = re.search(r'총\s*<em[^>]*>\s*([\d,]+)\s*</em>\s*건', h)
    total = int(tot.group(1).replace(",", "")) if tot else 0
    rows = []
    for m in ROW_RE.finditer(h):
        rows.append({
            "row_no": int(m.group(1)),
            "seq": m.group(2),
            "brd_id": m.group(3),
            "title": html.unescape(re.sub(r"\s+", " ", strip_tags(m.group(4)))).strip(),
        })
    return total, rows


def cmd_scan(pages=None):
    d = load_list()
    if not pages:
        pages = (d.get("total", 1748) + 9) // 10
    done = set(d.get("pages_done") or [])
    todo = [p for p in range(1, pages + 1) if p not in done]
    print(f"목록 훑기: page 1~{pages} (남은 {len(todo)}쪽)", flush=True)

    def job(pg):
        try:
            h = post(LIST_URL, {"brdId": BRD_ID, "dataStts": "Y", "seq": "", "multiItmSeq": "",
                                "pageIndex": str(pg), "searchCondition": "0", "searchKeyword": ""})
            total, rows = parse_list(h)
            if not rows and pg <= 190:
                return pg, 0, [], "빈 응답"
            return pg, total, rows, None
        except Exception as e:  # noqa: BLE001
            return pg, 0, [], str(e)

    with ThreadPoolExecutor(max_workers=4) as ex:
        for pg, total, rows, err in ex.map(job, todo):
            if err:
                print(f"  ! page {pg}: {err}", flush=True)
                continue
            if total:
                d["total"] = total
            for r in rows:
                d["items"].setdefault(r["seq"], r)
            done.add(pg)
            d["pages_done"] = sorted(done)
            time.sleep(0.05)
    save_list(d)
    print(f"누적 목록 {len(d['items'])}건 (전체 {d.get('total')}건)", flush=True)


def cmd_cats():
    """품목 탭별 목록을 훑어 각 사례의 원천 품목 분류를 붙인다(재개 가능)."""
    d = load_list()
    cats = d.get("cats") or {}
    cats_done = set(d.get("cats_done") or [])
    for tab, label in TABS:
        if tab in cats_done:
            continue
        pg = 1
        got = 0
        while True:
            h = post(LIST_URL, {"brdId": BRD_ID, "dataStts": "Y", "seq": "", "multiItmSeq": tab,
                                "pageIndex": str(pg), "searchCondition": "0", "searchKeyword": ""})
            total, rows = parse_list(h)
            cat_pages = (total + 9) // 10 if total else 1
            for r in rows:
                lst = cats.setdefault(r["seq"], [])
                if label not in lst:
                    lst.append(label)
                got += 1
            if pg >= cat_pages or not rows:
                break
            pg += 1
            time.sleep(0.08)          # 탭 목록은 천천히(서버 부담 최소화)
        cats_done.add(tab)
        d["cats"] = cats
        d["cats_done"] = sorted(cats_done)
        save_list(d)
        print(f"  탭 {label}: {got}건 (누적 분류 {len(cats)}건)", flush=True)


KNOWN_LABELS = ("파일첨부", "사건개요", "당사자주장", "판단", "결정사항", "관련법률")
LEGACY_HEAD = re.compile(
    r"^\s*(?:\d+\s*\.|[ⅠⅡⅢⅣⅤ]\.|[가-힣]\.)?\s*"
    r"(사건\s*개요|사건의\s*개요|당사자\s*주장|당사자의?\s*주장|위원회\s*판단|판단|결정\s*사항|조정\s*내용|결정\s*내용|관련\s*법률)\s*$")


def cell_text(cell):
    cell = re.sub(r"(?is)<!--.*?-->", " ", cell)
    cell = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", cell)
    return strip_tags(cell)


def norm_label(label):
    return re.sub(r"\s+", "", label or "")


def parse_detail(seq, h):
    """boardsDtl.do HTML → 결정사례 원문 필드

    최신 페이지: <tr class=v_mobchg><th>사건개요</th><td>…</td></tr> 5개 섹션.
    옛 페이지(2002~2007): 한 셀 안에 편집기 HTML(<TABLE> 등)이 통째로 들어 있어
    <th>판단</th> 하나만 있고 본문 안에 「1. 사건개요 … 4. 결정사항」 머리글이 있다.
    """
    m = re.search(r'(?is)<div class="board_v_tit">\s*<h4>(.*?)</h4>', h)
    title = html.unescape(re.sub(r"\s+", " ", strip_tags(m.group(1)))).strip() if m else ""

    m = re.search(r'(?is)<th scope="row">수정일</th>\s*<td>(.*?)</td>', h)
    date = html.unescape(strip_tags(m.group(1))).strip() if m else ""
    m = re.search(r'<th scope="row">조회수</th>\s*<td>(.*?)</td>', h)
    hits = html.unescape(strip_tags(m.group(1))).strip() if m else ""

    # 첨부파일
    files = []
    for fm in re.finditer(r'(?is)<p class="file_tit">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', h):
        files.append({"url": html.unescape(fm.group(1)),
                      "name": html.unescape(re.sub(r"\s+", " ", strip_tags(fm.group(2)))).strip()})

    i = h.find('<div class="board_view">')
    j = h.find('<div class="board_v_btn', i if i >= 0 else 0)
    vb = h[i:j] if i >= 0 and j > i else h

    ths = list(re.finditer(r'(?is)<th[^>]*>\s*([^<]{1,24}?)\s*</th>', vb))
    secs, order = {}, []
    for k, tm in enumerate(ths):
        label = norm_label(html.unescape(tm.group(1)))
        if label not in KNOWN_LABELS or label in secs:
            continue
        end = len(vb)
        for nx in ths[k + 1:]:
            nl = norm_label(html.unescape(nx.group(1)))
            if nl in KNOWN_LABELS or nl in ("수정일", "조회수"):
                end = nx.start()
                if nl in KNOWN_LABELS:
                    break
        txt = cell_text(vb[tm.end():end])
        txt = txt.replace("\r\n", "\n").replace("\r", "\n")
        for _ in range(3):
            t2 = re.sub(r"\s*<[^<>\n]{0,120}$", "", txt)
            if t2 == txt:
                break
            txt = t2
        txt = re.sub(r"\n{2,}", "\n", txt).strip()
        if txt or label == "파일첨부":
            secs[label] = txt
            if label != "파일첨부":
                order.append(label)

    # 옛 형식: 판단 셀 하나에 「1. 사건개요 … 4. 결정사항」 머리글이 들어 있음
    if list(secs.keys()) == ["판단"] and "사건개요" not in secs:
        lines = secs["판단"].split("\n")
        cur, buf, newsecs, neworder = None, [], {}, []
        for ln in lines:
            hm = LEGACY_HEAD.match(ln)
            if hm:
                if cur is not None:
                    newsecs[cur] = "\n".join(buf).strip()
                cur = norm_label(hm.group(1))
                if cur == "위원회판단":
                    cur = "판단"
                if cur not in newsecs:
                    neworder.append(cur)
                buf = []
            elif cur is not None:
                buf.append(ln)
        if cur is not None:
            newsecs[cur] = "\n".join(buf).strip()
        if neworder:
            secs = newsecs
            order = [x for x in neworder if x in secs]

    def pick(*names):
        for n in names:
            if n in secs and secs[n]:
                return secs[n]
        return ""

    return {
        "title": title,
        "date": date,
        "hits": hits,
        "files": files,
        "sections": secs,
        "section_order": order,
        "synopsis": pick("사건개요"),
        "claim": pick("당사자주장"),
        "judgment": pick("판단"),
        "decision": pick("결정사항", "조정내용", "결정내용"),
        "law": pick("관련법률"),
        "extra": {k: v for k, v in secs.items()
                  if k not in ("사건개요", "당사자주장", "판단", "결정사항", "관련법률", "파일첨부")},
    }


def cmd_fetch(count, workers=4):
    d = load_list()
    items = list(d["items"].values())
    cats = d.get("cats") or {}

    def have(seq):
        p = os.path.join(RAW, f"kca_{seq}.json")
        return os.path.exists(p) and os.path.getsize(p) > 400

    todo = [x for x in items if not have(x["seq"])]
    # 최신(목록 번호 큰 것 = 최근 등록) 순
    todo.sort(key=lambda x: -x["row_no"])
    print(f"상세 수집 대상 {len(todo)}건 중 이번에 {count}건 (이미 있음 {len(items) - len(todo)}건)", flush=True)
    todo = todo[:count]

    def job(it):
        seq = it["seq"]
        try:
            h = post(DET_URL, {"brdId": BRD_ID, "dataStts": "Y", "seq": seq, "multiItmSeq": "",
                               "pageIndex": "1", "searchCondition": "0", "searchKeyword": ""},
                     referer="https://www.kca.go.kr/odr/cm/in/exmplBjItem.do")
            det = parse_detail(seq, h)
            if not det["title"] and not det["decision"] and not det["synopsis"]:
                return seq, "empty"
            rec = {
                "seq": seq,
                "brd_id": BRD_ID,
                "row_no": it["row_no"],
                "title": det["title"] or it["title"],
                "date": det["date"],
                "hits": det["hits"],
                "cats": cats.get(seq, []),
                "synopsis": det["synopsis"],
                "claim": det["claim"],
                "judgment": det["judgment"],
                "decision": det["decision"],
                "law": det["law"],
                "sections": det["sections"],
                "section_order": det["section_order"],
                "files": det["files"],
                "src": f"{SRC_URL}?seq={seq}",
                "detail_url": f"{DET_URL}?seq={seq}&brdId={BRD_ID}",
            }
            json.dump(rec, open(os.path.join(RAW, f"kca_{seq}.json"), "w", encoding="utf-8"),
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
            time.sleep(0.02)
    print(f"완료 ok={ok} empty={empty} fail={fail} ({time.time()-t0:.0f}s)")


def _short(p):
    if not os.path.exists(p):
        return True
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return True
    tot = sum(len(d.get(k) or "") for k in ("synopsis", "claim", "judgment", "decision", "law"))
    return tot < 250


def cmd_refetch(workers=4):
    """본문이 짧게 들어온 기존 파일(옛 형식·첨부형)을 상세 페이지에서 다시 파싱한다."""
    d = load_list()
    items = {x["seq"]: x for x in d["items"].values()}
    todo = []
    for seq in items:
        p = os.path.join(RAW, f"kca_{seq}.json")
        if (not os.path.exists(p)) or _short(p):
            todo.append(items[seq])
    print(f"다시 받기 대상 {len(todo)}건", flush=True)

    def job(it):
        seq = it["seq"]
        try:
            h = post(DET_URL, {"brdId": BRD_ID, "dataStts": "Y", "seq": seq, "multiItmSeq": "",
                               "pageIndex": "1", "searchCondition": "0", "searchKeyword": ""})
            det = parse_detail(seq, h)
            old = {}
            p = os.path.join(RAW, f"kca_{seq}.json")
            if os.path.exists(p):
                old = json.load(open(p, encoding="utf-8"))
            rec = {
                "seq": seq, "brd_id": BRD_ID, "row_no": it["row_no"],
                "title": det["title"] or it["title"], "date": det["date"] or old.get("date", ""),
                "hits": det["hits"] or old.get("hits", ""), "cats": old.get("cats", d.get("cats", {}).get(seq, [])),
                "synopsis": det["synopsis"], "claim": det["claim"], "judgment": det["judgment"],
                "decision": det["decision"], "law": det["law"],
                "sections": det["sections"], "section_order": det["section_order"], "files": det["files"],
                "src": f"{SRC_URL}?seq={seq}",
                "detail_url": f"{DET_URL}?seq={seq}&brdId={BRD_ID}",
            }
            if old.get("pdf_text"):
                rec["pdf_text"] = old["pdf_text"]
                if old.get("pdf_sections"):
                    rec["pdf_sections"] = old["pdf_sections"]
            json.dump(rec, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            tot = sum(len(rec[k]) for k in ("synopsis", "claim", "judgment", "decision", "law"))
            return seq, f"ok:{tot}:{len(rec['files'])}"
        except Exception as e:  # noqa: BLE001
            return seq, f"fail:{e}"

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (seq, st) in enumerate(ex.map(job, todo), 1):
            if st.startswith("fail"):
                print(f"  ! {seq} {st}", flush=True)
            if i % 100 == 0:
                print(f"  진행 {i}/{len(todo)} ({time.time()-t0:.0f}s)", flush=True)
    print("다시 받기 완료", flush=True)


def extract_pdf_text(raw):
    import io
    try:
        import pymupdf as fitz
    except Exception:  # noqa: BLE001
        import fitz  # type: ignore
    doc = fitz.open(stream=raw, filetype="pdf")
    return "\n".join(p.get_text() for p in doc)


PDF_HEAD = {
    "사건개요": "사건개요", "당사자주장": "당사자주장", "위원회판단": "판단", "판단": "판단",
    "조정내용": "결정사항", "결정사항": "결정사항", "조정결정": "결정사항", "결정내용": "결정사항",
}
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
PAGENO_RE = re.compile(r"^-\s*\d+\s*-$")


def pdf_clean(t):
    lines = []
    for ln in (t or "").split("\n"):
        s = ln.strip()
        if not s or UUID_RE.match(s) or PAGENO_RE.match(s):
            continue
        lines.append(re.sub(r"[ \t]+", " ", ln).strip())
    out = "\n".join(lines)
    out = re.sub(r"\n{2,}", "\n", out)
    return out.strip()


def pdf_sections(text):
    """첨부 PDF(2022년 의료분쟁 조정례)의 「1 사건 개요 / 2 당사자 주장 / 3 위원회 판단 / 4 조정 내용」 분해.
    PDF 추출에서는 숫자 줄과 머리글 줄이 따로 떨어져 나오는 경우가 많다."""
    lines = [l.strip() for l in (text or "").replace("\r", "").split("\n")]
    out, order, cur, buf = {}, [], None, []
    i = 0
    while i < len(lines):
        ln = re.sub(r"\s+", "", lines[i])
        key = PDF_HEAD.get(ln)
        if key is None and re.fullmatch(r"\d{1,2}", ln):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                key = PDF_HEAD.get(re.sub(r"\s+", "", lines[j]))
                if key is not None:
                    i = j
        if key is not None:
            if cur is not None:
                out[cur] = pdf_clean("\n".join(buf))
            cur = key
            if cur not in out:
                order.append(cur)
            buf = []
        elif cur is not None:
            buf.append(lines[i])
        i += 1
    if cur is not None:
        out[cur] = pdf_clean("\n".join(buf))
    return out, order


def cmd_pdf(workers=3):
    """첨부 PDF만 있는 사례: PDF를 받아 원문 텍스트를 kca_<seq>.json 에 pdf_text/pdf_sections 로 저장."""
    d = load_list()
    items = {x["seq"]: x for x in d["items"].values()}
    todo = []
    for seq in items:
        p = os.path.join(RAW, f"kca_{seq}.json")
        if not os.path.exists(p):
            continue
        r = json.load(open(p, encoding="utf-8"))
        tot = sum(len(r.get(k) or "") for k in ("synopsis", "claim", "judgment", "decision", "law"))
        if tot < 250 and r.get("files") and not r.get("pdf_sections") and "사례집" not in (r.get("title") or ""):
            todo.append((seq, r))
    print(f"PDF 첨부 대상 {len(todo)}건", flush=True)
    for seq, r in todo:
        if r.get("pdf_text"):
            txt = r["pdf_text"]
            secs, order = pdf_sections(txt)
            r["pdf_sections"] = secs
            r["pdf_order"] = order
            r["pdf_file"] = r["files"][0]["name"]
            json.dump(r, open(os.path.join(RAW, f"kca_{seq}.json"), "w", encoding="utf-8"), ensure_ascii=False)
            print(f"  {seq} 재분해 text={len(txt)} secs={list(secs)}", flush=True)
            continue
        u = r["files"][0]["url"]
        try:
            raw = b""
            for i in range(3):
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": r.get("detail_url", "")})
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        raw = resp.read()
                    break
                except Exception:  # noqa: BLE001
                    time.sleep(1.5 * (i + 1))
            if not raw.startswith(b"%PDF"):
                print(f"  ! {seq} PDF 아님 ({len(raw)}B)", flush=True)
                continue
            txt = extract_pdf_text(raw)
            secs, order = pdf_sections(txt)
            r["pdf_text"] = txt.strip()
            r["pdf_sections"] = secs
            r["pdf_order"] = order
            r["pdf_file"] = r["files"][0]["name"]
            r["pdf_pages"] = len(re.findall(r"\n-\s*\d+\s*-\n", txt)) or txt.count("\f") + 1
            json.dump(r, open(os.path.join(RAW, f"kca_{seq}.json"), "w", encoding="utf-8"), ensure_ascii=False)
            print(f"  {seq} PDF {len(raw)//1024}KB text={len(txt)} secs={list(secs)}", flush=True)
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {seq} {e}", flush=True)


def cmd_status():
    d = load_list()
    files = [f for f in os.listdir(RAW) if f.startswith("kca_") and f.endswith(".json") and f != "kca_list.json"]
    print(f"목록 {len(d.get('items', {}))}건 / 전체 {d.get('total')} / 상세 원문 {len(files)}건 / 탭 분류 {len(d.get('cats') or {})}건")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "scan":
        cmd_scan(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif cmd == "cats":
        cmd_cats()
    elif cmd == "refetch":
        cmd_refetch(int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    elif cmd == "pdf":
        cmd_pdf()
    elif cmd == "fetch":
        cmd_fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 50,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 4)
    else:
        cmd_status()
