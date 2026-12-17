#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 수집기 — 국가법령정보센터(law.go.kr) 공개 판례를 실제로 조회해 모은다.

  python3 tools/fetch_prec.py search    # 카테고리별 검색 → data/raw/search_<cat>.json
  python3 tools/fetch_prec.py detail    # 검색 결과의 판례 본문 수집 → data/raw/prec_<seq>.json (재개 가능)
  python3 tools/fetch_prec.py build     # 원문에서 필드 정제 → data/index.json + data/chunks/

가짜 판례는 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 뽑아 쓴다.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html import unescape

BASE = "https://www.law.go.kr/LSW"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)

# 카테고리 → (표시명, 검색어 목록)
PLAN = [
    ("criminal", "형사", ["사기", "보이스피싱", "횡령", "업무상배임", "폭행", "상해",
                        "음주운전", "명예훼손", "모욕", "강간", "성폭력", "준강간",
                        "절도", "공갈", "유사수신", "조직폭력", "마약", "스토킹",
                        "아동학대", "통신매체이용음란", "컴퓨터등사용사기", "배임수증재"]),
    ("civil", "민사·돈", ["대여금", "차용금", "손해배상", "부당이득", "약정금", "구상금",
                        "투자금", "보증금반환", "금전소비대차", "채무부존재확인"]),
    ("build", "공사·계약", ["공사대금", "하도급", "도급계약", "용역비", "하자보수",
                         "지체상금", "위약금", "계약해제", "건설공사", "시설공사",
                         "설비공사"]),
    ("estate", "부동산·임대차", ["전세사기", "임대차보증금", "상가건물", "권리금",
                              "건물인도", "명도", "매매대금", "분양대금", "가등기",
                              "소유권이전등기"]),
    ("labor", "산재·노동", ["업무상재해", "산업재해", "부당해고", "해고무효",
                          "임금체불", "퇴직금", "근로기준법", "산재보험",
                          "직업병", "과로사", "근로자지위확인", "최저임금"]),
    ("traffic", "교통사고", ["교통사고", "자동차손해배상", "뺑소니", "도주차량",
                          "과실비율", "자동차보험", "무면허운전", "중상해교통사고"]),
    ("family", "가사·이혼·상속", ["이혼", "재산분할", "양육비", "친권", "유류분",
                               "상속재산분할", "유언", "위자료", "면접교섭",
                               "혼인무효", "기여도"]),
    ("admin", "행정·기타", ["영업정지", "과징금", "허가취소", "부과처분취소",
                          "조세", "정보공개", "개발행위", "면허취소", "취소소송",
                          "국가배상"]),
    ("medical", "의료사고", ["의료사고", "진료과실", "설명의무", "손해배상(의)", "의료분쟁",
                          "오진", "수술상 과실", "마취", "의료법 위반", "진료"]),
    ("defamation", "명예훼손·악플", ["명예훼손", "모욕", "정보통신망법", "공연성", "악플",
                                "사이버 명예훼손", "허위사실 적시"]),
    ("insurance", "보험금 분쟁", ["보험금", "보험계약", "고지의무", "면책", "상해보험",
                                "질병보험", "보험금청구", "보험자"]),
    ("neighbor", "이웃·누수·층간소음", ["누수", "층간소음", "반려견", "개 물림", "점유자 책임",
                                  "공작물 책임", "소음", "건물 소유자 손해배상"]),
    ("housing", "지주택·분양", ["지역주택조합", "안심보장증서", "조합가입", "분담금",
                              "분양계약 해제", "지역주택조합 분담금", "분양대금 반환"]),
    ("resale", "중고거래·환불", ["물품대금", "전자상거래", "청약철회", "환불", "하자담보",
                              "중고거래", "매매대금", "계약해제"]),
]


def get(url, tries=3, sleep=0.6):
    if not url.startswith("http"):
        url = BASE + url
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": "https://www.law.go.kr/",
    })
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"fetch failed: {url} ({last})")


def strip_tags(html):
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>", "\n", html)
    html = re.sub(r"(?i)</(p|div|li|tr|h4)>", "\n", html)
    html = re.sub(r"<[^>]+>", "", html)
    html = unescape(html)
    html = html.replace("\xa0", " ")
    html = re.sub(r"[ \t]+", " ", html)
    html = re.sub(r"\n\s*\n+", "\n", html)
    return html.strip()


ROW_RE = re.compile(r"(?is)<tr>(.*?)</tr>")
SEQ_RE = re.compile(r"precView\('(\d+)'")


def search(query, pg=1, outmax=90):
    url = (f"/precSc.do?menuId=6&subMenuId=44&tabMenuId=213"
           f"&query={urllib.parse.quote(query)}&pg={pg}&outmax={outmax}")
    html = get(url)
    rows = []
    for blk in ROW_RE.findall(html):
        m = SEQ_RE.search(blk)
        if not m:
            continue
        seq = m.group(1)
        title_html = blk
        txt = strip_tags(title_html)
        txt = re.sub(r"\s+", " ", txt).strip()
        if not txt:
            continue
        is_excerpt = '<p class="tx"' in blk
        if not is_excerpt:
            txt = re.sub(r"^\d{1,3}\s+", "", txt)  # 맨 앞 행 번호 제거
        rows.append({"seq": seq, "text": txt, "excerpt": is_excerpt})
    # 같은 seq의 (제목행, 요지행) 을 합친다
    out = {}
    for r in rows:
        cur = out.setdefault(r["seq"], {"seq": r["seq"], "title": "", "snippet": ""})
        if r["excerpt"]:
            cur["snippet"] = cur["snippet"] or r["text"]
        else:
            cur["title"] = cur["title"] or r["text"]
    return [v for v in out.values() if v["title"]]


def cmd_search(only=None):
    index = {}
    for key, name, queries in PLAN:
        if only and key not in only:
            continue
        found = {}
        for q in queries:
            try:
                rows = search(q)
            except Exception as e:  # noqa: BLE001
                print("  !", key, q, e)
                continue
            print(f"  {key:9s} {q:12s} → {len(rows)}")
            for r in rows:
                if r["seq"] not in found:
                    found[r["seq"]] = dict(r, query=q)
            time.sleep(0.5)
        data = list(found.values())
        with open(os.path.join(RAW, f"search_{key}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        index[key] = len(data)
        print(f"[{name}] {len(data)}건 후보")
    print(index)


H4_RE = re.compile(r'(?is)<h4[^>]*id="([a-zA-Z]+)-(\d+)"[^>]*>(.*?)</h4>')


def section(html, prefix, seq):
    """h4 id="<prefix>-<seq>" 부터 다음 h4 까지 본문."""
    start_tag = re.search(rf'(?is)<h4[^>]*id="{prefix}-{seq}"[^>]*>', html)
    if not start_tag:
        return ""
    start = start_tag.end()
    nxt = re.search(r"(?is)<h4[^>]*id=\"[a-zA-Z]+-\d+\"", html[start:])
    end = start + nxt.start() if nxt else len(html)
    return strip_tags(html[start:end])


def hidden(html, name_id, attr="id"):
    m = re.search(rf'(?is)<input[^>]*{attr}="{name_id}"[^>]*value="([^"]*)"', html)
    return unescape(m.group(1)).strip() if m else ""


def cmd_detail(budget=120, target_file="targets.json"):
    seqs = []
    tp = os.path.join(RAW, target_file)
    if os.path.exists(tp):
        for r in json.load(open(tp, encoding="utf-8")):
            seqs.append((r["category"], r["seq"]))
    else:
        for key, _name, _q in PLAN:
            p = os.path.join(RAW, f"search_{key}.json")
            if os.path.exists(p):
                for r in json.load(open(p, encoding="utf-8")):
                    seqs.append((key, r["seq"]))
    done = 0
    for key, seq in seqs:
        out = os.path.join(RAW, f"prec_{seq}.json")
        if os.path.exists(out):
            continue
        if done >= budget:
            print("budget reached", done)
            return
        try:
            html = get(f"/precInfoP.do?precSeq={seq}&viewCls=precInfoP")
        except Exception as e:  # noqa: BLE001
            print("  !", seq, e)
            continue
        rec = {
            "seq": seq,
            "category": key,
            "case_name": hidden(html, "precNm", "name"),
            "case_no": hidden(html, "precNo", "name"),
            "date": hidden(html, "precYd", "name"),
            "header": "",
            "issues": section(html, "sa", seq),
            "holding": section(html, "yo", seq),
            "ref_law": section(html, "conLsJo", seq) or section(html, "conJo", seq),
            "full": section(html, "jun", seq),
        }
        m = re.search(r'(?is)<div class="ct_sub">\s*<span>(.*?)</span>', html)
        if m:
            rec["header"] = re.sub(r"\s+", " ", strip_tags(m.group(1))).strip()
        if not rec["holding"] and not rec["issues"]:
            os.remove(out) if os.path.exists(out) else None
            print("  - empty", seq)
            continue
        with open(out, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        done += 1
        print(f"  + {seq} {rec['case_no']} {rec['case_name'][:34]}")
        time.sleep(0.45)
    print("saved", done)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "search"
    if cmd == "search":
        cmd_search(set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None)
    elif cmd == "detail":
        cmd_detail(int(sys.argv[2]) if len(sys.argv) > 2 else 120,
                   sys.argv[3] if len(sys.argv) > 3 else "targets.json")
    else:
        print(__doc__)
